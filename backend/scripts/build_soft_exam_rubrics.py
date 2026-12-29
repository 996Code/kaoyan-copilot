"""软考高级资格四科（分析师 / 架构师 / 网规师 / 规管师）逐条采分点 rubric 生成。

背景（2026-12-21）
------------------
高项的主观题已有逐题 rubric（`build_gaoxiang_case_rubric.py` /
`build_gaoxiang_essay_rubric.py`），其余域由 `build_domain_rubrics.py` 批量补。
这四个新科目是第三种形态 —— 参考答案的形态**各不相同**：

  * 分析师 2018 上「试题1」：一条 subQuestion 里含**三个小问**（【问题1】/
    【问题2】/【问题3】），参考答案也按【问题N】分段 → 按标记切。
  * 架构师 2020 下「试题1」：参考答案是「(1)性能：指… (2)可用性：…」的
    编号列表 → 按编号切。
  * 网规师 2021 下「试题1」：参考答案是 **JSON 形态**
    （`{"1.1优点1": "实现用户二层隔离…"}`）→ 先解析 JSON，按 key 切。
  * 规管师 2022 上「试题1」：参考答案是 `{"1.1": "（1）服务人员；…"}` →
    同样是 JSON，但 value 是整段文字 → 按 key 切后再按分号切。

所以这里**不能**直接套 `build_domain_rubrics.py` 的申论拆条器 —— 得分拆条器
把 JSON 形态的参考答案当纯文本切，切出一堆带 `{"1.1"` 的碎片。

本脚本的拆条策略（按顺序尝试，规则优先）：
  1. **【问题N】标记**（分析师）—— 按标记切，段内再按分号/句号细分；
  2. **JSON 形态**（网规师 / 规管师）—— 解析成 dict，按 key 切（value 是整段
     就整条算一个采分点，因为 JSON key 本身就是「小问编号→答案」）；
  3. **编号列表**（架构师 `(1)`/`1.`/`一、`）—— 按编号切；
  4. **分号 / 句号切**（通用兜底）；
  5. 拆不出 ≥2 条 → **LLM 兜底**（把参考答案重写成可逐条判分的要点）。

用法（backend 目录）：
  .venv/bin/python -I scripts/build_soft_exam_rubrics.py --dry
  .venv/bin/python -I scripts/build_soft_exam_rubrics.py --only analyst
  .venv/bin/python -I scripts/build_soft_exam_rubrics.py --rebuild
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.rubric_split import split_points_by_length  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.llm import chat_complete, llm_ready  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.core.soft_exam import SUBJECT_BY_CODE  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

CONCURRENCY = 4
BATCH = 100
MIN_POINTS = 2

# ---------------------------------------------------------------- 拆条

# 【问题1】/【问题2】
_Q_MARK = re.compile(r"【\s*问题\s*(\d+)\s*】")
# 编号列表：`(1)` `（1）` `1.` `1、` `一、`
_NUM_SEG = re.compile(r"(?:^|(?<=[\n。；;）)]))\s*[(（]?(\d{1,2})[)）]?\s*[.．、]?\s*(?=\S)")
_CN_SEG = re.compile(r"(?:^|(?<=[\n。；;）)]))\s*([一二三四五六七八九十]{1,3})\s*[、.．]\s*(?=\S)")
# JSON 形态的参考答案
_JSON_START = re.compile(r"^\s*\{")
_TRAILER = re.compile(r"(?:【\s*参考答案说明\s*】.*|\!\[[^\]]*\]\([^)]*\)|\*\*\s*作答要求[：:].*)$", re.S)
_INLINE_SCORE = re.compile(r"[（(]\s*\d{1,2}(?:\.\d)?\s*分\s*[)）]")


def _clean(text: str) -> str:
    t = (text or "").replace("\\n", "\n")
    # 上游把「### 【参考答案】」当标题留在答案开头（后面可能接正文，也可能空）
    t = re.sub(r"^#{1,6}\s*【\s*参考答案\s*】\s*\n?", "", t)
    t = _TRAILER.sub("", t)
    t = _INLINE_SCORE.sub("", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def _split_json_answer(text: str) -> list[str]:
    """参考答案是 JSON → 按 key 切成采分点。

    `{"1.1优点1": "实现用户二层隔离，避免广播风暴", …}`
    → ["实现用户二层隔离，避免广播风暴", …]

    key 本身带分值信息（「1.1」「(1)」）→ 丢掉 key，只留 value；
    value 太长的（整段答案）→ 再按分号切一刀。

    **上游的 JSON 常带尾逗号 / 单引号 / 换行**，标准 json.loads 会失败 →
    先做一轮宽松修复（去尾逗号、单引号转双引号）再解析。
    """
    t = _clean(text)
    if not _JSON_START.match(t):
        return []
    # 去掉可能的 markdown 代码块围栏
    t = t.strip("`").strip()
    obj = _loads_loose(t)
    if not isinstance(obj, dict):
        return []
    out: list[str] = []
    for k, v in obj.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                s = str(v2).strip()
                if len(s) >= 4:
                    out.append(s)
            continue
        s = str(v).strip()
        if len(s) < 4:
            continue
        # value 是一整段（分号多）→ 再切；否则整条算一个采分点
        parts = [p.strip(" ；;。") for p in re.split(r"[；;]", s) if len(p.strip(" ；;。")) >= 8]
        if len(parts) >= 2:
            out.extend(parts)
        else:
            out.append(s)
    return out


def _loads_loose(text: str):
    """宽松 JSON 解析：标准解析失败时逐级修复。

    上游的「参考答案 JSON」是人手写的，常见三种毛病：
      * 尾逗号 `{"a":1,}`
      * 单引号 `{'a':1}`
      * 值里有裸换行
    """
    try:
        return json.loads(text)
    except ValueError:
        pass
    # ① 去尾逗号
    t = re.sub(r",\s*([}\]])", r"\1", text)
    try:
        return json.loads(t)
    except ValueError:
        pass
    # ② 单引号 → 双引号（只处理键与值的引号，不动内容里的中文引号）
    t2 = re.sub(r"(?<![\w\\])'([^'\\]*)'", r'"\1"', t)
    try:
        return json.loads(t2)
    except ValueError:
        pass
    # ③ 控制字符（裸换行/制表）→ 空格
    t3 = re.sub(r"[\x00-\x1f]", " ", t2)
    try:
        return json.loads(t3)
    except ValueError:
        return None


def _split_qmark(text: str) -> list[str]:
    """按【问题N】标记切（分析师形态）。"""
    t = _clean(text)
    marks = list(_Q_MARK.finditer(t))
    if len(marks) < 2:
        return []
    out: list[str] = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(t)
        seg = t[m.end(): end].strip(" \n。；;：:")
        if len(seg) >= 8:
            # 段内再按分号切（一个【问题N】里往往有多个要点）
            parts = [p.strip(" 。；;") for p in re.split(r"[；;]", seg) if len(p.strip(" 。；;")) >= 8]
            out.extend(parts if len(parts) >= 2 else [seg])
    return out


def _split_numbered(text: str) -> list[str]:
    """按编号列表切（架构师 `(1)` 形态）。"""
    t = _clean(text)
    for seg_re in (_NUM_SEG, _CN_SEG):
        marks = list(seg_re.finditer(t))
        if len(marks) >= 2:
            out: list[str] = []
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(t)
                seg = t[m.end(): end].strip(" \n、。;；：:")
                if len(seg) >= 6:
                    out.append(seg)
            if len(out) >= 2:
                return out
    return []


def _split_generic(text: str) -> list[str]:
    """通用兜底：分号 → 句号 → 换行。"""
    t = _clean(text)
    if not t:
        return []
    semi = [s.strip(" 。；;") for s in re.split(r"[；;]", t) if len(s.strip(" 。；;")) >= 10]
    if len(semi) >= 2:
        return semi
    paras = [s.strip() for s in t.split("\n") if len(s.strip()) >= 10]
    if len(paras) >= 2:
        return paras
    sents = [s.strip(" 。；;") for s in re.split(r"(?<=。)", t) if len(s.strip()) >= 12]
    if len(sents) >= 2:
        return sents
    return []


def points_of(q: Question) -> list[str]:
    """参考答案 → 采分点列表（规则优先，按可靠性排序）。"""
    text = q.answer or ""
    if not text.strip():
        return []
    for fn in (_split_json_answer, _split_qmark, _split_numbered, _split_generic):
        pts = fn(text)
        if len(pts) >= MIN_POINTS:
            return pts
    return []


def _title(q: Question) -> str:
    raw = q.raw or {}
    for k in ("case_title", "title", "paper"):
        v = raw.get(k)
        if v:
            return str(v)[:40]
    stem = (q.stem or "").replace("\n", " ")
    return stem[:40]


def split_point(text: str, limit: int = 220) -> list[str]:
    """采分点过长 → **按句末切成子采分点**（不切半句，也不丢内容）。

    实现收敛到 `app/core/rubric_split.py`（**唯一事实源**）。

    旧实现自己写的切句正则 `[^。！？；\n]*[。！？；]?[^。！？；\n]*` 是
    **贪婪**的 —— 句末标点会被下一段正文吞掉，于是「按句切」从来没切过，
    最后落到 `buf[:limit]` 的硬截断兜底（全库审计：45 条 ≥215 字的采分点
    里 35 条句中被砍断）。
    """
    return split_points_by_length(text, limit)


def allocate(points: list[str], total: float) -> list[dict]:
    """按条数均分满分（最后一条补齐误差）。

    **过长的采分点先按句切小**（`split_point`）—— 宁可多点少分，
    也不要给 AI 阅卷一句被硬切的残句。
    """
    if not points:
        return []
    total = round(float(total or 0), 1)
    flat: list[str] = []
    for p in points:
        flat.extend(split_point(p))
    if not flat:
        return []
    per = round(total / len(flat), 1)
    vals = [per] * len(flat)
    vals[-1] = round(total - per * (len(flat) - 1), 1)
    return [{"point": p, "score": v} for p, v in zip(flat, vals)]


def rubric_text(q: Question, items: list[dict]) -> str:
    is_essay = q.module.code.endswith("_essay")
    if is_essay:
        head = f"软考论文「{_title(q)}」（满分 {float(q.score or 0):g} 分）逐条采分点评分细则。"
        extra = [
            "",
            "【论文专项要求】（与采分点并行检查）",
            "必须有本人参与的具体项目背景与角色说明，否则本题不超过 60%；",
            "理论论述要落到该主题的核心方法/技术/工具，不能只罗列名词；",
            "要有实施过程与效果（做法、数据、问题、解决），空泛论述不得高分；",
            "结构与行文：提纲清晰、分段合理、表达流畅。",
        ]
    else:
        head = f"软考案例分析「{_title(q)}」（满分 {float(q.score or 0):g} 分）逐条采分点评分细则。"
        extra = [
            "",
            "【通用扣分项】（与采分点并行检查，命中即扣）",
            "脱离案例材料凭空作答 → 对应采分点不给分；",
            "只抄材料原文未归纳成结论 → 该点只给一半分；",
            "术语用错、答非所问 → 该点不给分；",
            "超出题目字数限制 → 总分不超过 60%。",
        ]
    lines = [
        head,
        "按下列采分点逐条对照给分（写到的点给分，没写到的点不给分；同一点写得多不额外加分，只按该点分值封顶）。",
        "",
        "【采分点】",
    ]
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. （{it['score']} 分）{it['point']}")
    lines += [
        "",
        "【总体评分档次】",
        "85%以上 = 绝大多数采分点都写到，且推理正确、表述准确；",
        "70%-85% = 主要采分点写到，个别遗漏或表述不准；",
        "55%-70% = 只写到部分要点，或要点脱离案例事实；",
        "55%以下 = 答非所问、要点全错或基本无有效作答。",
    ]
    lines += extra
    return "\n".join(lines)


async def llm_points(q: Question, cfg: dict) -> list[str]:
    """LLM 兜底：把参考答案重写成可逐条判分的要点。"""
    text = (q.answer or "")[:2500]
    stem = (q.stem or "")[:1200]
    if text.strip():
        prompt = (
            "下面是软考主观题的「参考答案」。请把它拆成 3~7 条**可逐条判分**的采分点，"
            "每条以「应该写到什么程度」的形式表述，不要照抄原文长句。\n"
            "只输出 JSON 数组，形如 [\"要点1\", \"要点2\"]，每条 15~60 字，不要 markdown 代码块。\n\n"
            f"参考答案：\n{text}"
        )
    else:
        prompt = (
            "下面是软考主观题的「题目」，它还没有参考答案。"
            "请根据题目和作答要求，推断这道题**应该答到哪些方面**才能拿分，"
            "拆成 3~6 条可逐条判分的采分点，每条以「应该写到什么程度」的形式表述。\n"
            "只输出 JSON 数组，形如 [\"要点1\", \"要点2\"]，每条 15~60 字，不要 markdown 代码块。\n\n"
            f"题目：\n{stem}"
        )
    try:
        out = await chat_complete(
            [{"role": "system", "content": "你是阅卷专家助手。"},
             {"role": "user", "content": prompt}],
            cfg, temperature=0.2, timeout=120,
        )
    except Exception:  # noqa: BLE001
        return []
    m = re.search(r"\[.*\]", out, re.S)
    if not m:
        return []
    try:
        arr = json.loads(m.group(0))
    except ValueError:
        return []
    return [str(x).strip() for x in arr if str(x).strip()]


async def build(only: str | None, use_llm: bool, rebuild: bool, dry: bool) -> None:
    codes = [only] if only else [s.code for s in SUBJECT_BY_CODE.values()]
    with SessionLocal() as session:
        cfg = get_llm_config(session)
        total_all = ok_all = 0
        for code in codes:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                print(f"[{code}] 科目不存在，跳过")
                continue
            mods = session.scalars(
                select(Module).where(Module.subject_id == subject.id)
            ).all()
            mod_ids = [m.id for m in mods]
            qs = session.scalars(
                select(Question).where(
                    Question.module_id.in_(mod_ids), Question.qtype == "essay"
                )
            ).all()
            todo = [q for q in qs if rebuild or not (q.raw or {}).get("rubric_text")]
            print(f"[{code}] 主观题 {len(qs)} 道，待生成 {len(todo)} 道")

            async def one(q: Question) -> list[str]:
                pts = points_of(q)
                if len(pts) < MIN_POINTS and use_llm and llm_ready(cfg):
                    got = await llm_points(q, cfg)
                    if len(got) >= MIN_POINTS:
                        pts = got
                return pts

            ok = 0
            for i in range(0, len(todo), BATCH):
                chunk = todo[i: i + BATCH]
                results = await asyncio.gather(*(one(q) for q in chunk))
                for q, pts in zip(chunk, results):
                    if len(pts) < MIN_POINTS:
                        continue
                    items = allocate(pts, q.score)
                    if not items:
                        continue
                    raw = dict(q.raw or {})
                    raw["rubric_points"] = items
                    raw["rubric_text"] = rubric_text(q, items)
                    q.raw = raw
                    ok += 1
                if not dry:
                    session.commit()
                else:
                    session.flush()
                print(f"  进度 {min(i + BATCH, len(todo))}/{len(todo)}，已生成 {ok} 道")
            total_all += len(qs)
            ok_all += ok
        print(f"\n合计：主观题 {total_all} 道，本次生成 {ok_all} 条 rubric")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default=None, choices=sorted(SUBJECT_BY_CODE))
    ap.add_argument("--rebuild", action="store_true", help="已有 rubric 也重算")
    ap.add_argument("--no-llm", action="store_true", help="不调 LLM（只靠规则拆条）")
    args = ap.parse_args()
    asyncio.run(build(args.only, not args.no_llm, args.rebuild, args.dry))
