"""为高项**案例分析**子题生成逐条采分点的评分细则（rubric）。

背景（2026-12-17）：
  案例分析是「3 道大题 × 若干小问」的开放式主观题。库里案例题的形态有两类：

  ① **重建题**（`raw.sub_label` 有值，326 道）：来自 `scripts/fixtures/itpm_cases.json`，
     每道大题 = 一个题组（背景），每个小问 = 一条 Question，
     stem 只有小问正文，answer 是该小问的参考答案，score 按题面分配。
  ② **原始题**（`raw.sub_label` 为空，240 道）：结构化题库导入的原始记录，
     一条记录里塞了**多个小问**（stem 里带 `问题1（10分）`、`问题2（12分）`…），
     answer 也按 `问题N` 分块，且**分值标注与 score 字段不一致**
     （典型：q.score=75 但小问标注之和只有 25）。

  没有 rubric 时，`grading.rubric_for()` 回落到通用档次（问题识别30/依据30/结合25/表达15），
  报告页给出的「维度评语」与案例的实际采分点对不上。

本脚本做三件事：
  1. **分块**：把一条题按 `问题N（X分）` 切成若干小问块，每块带自己的分值与答案文本；
  2. **拆采分点**：每块的答案再拆成逐条采分点（规则优先，LLM 兜底）；
  3. **写回**：写入 `question.raw.rubric_points` / `rubric_text`，
     同时把题干带分值标注但 `score` 字段不一致的题修正为标注之和。

`grading.rubric_for()` 优先读 `rubric_text`（逐题细则），没有才回落到通用档次。

用法（backend 目录）：
  .venv/bin/python -I scripts/build_gaoxiang_case_rubric.py [--dry] [--only 17151] [--no-llm]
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
from app.models import Module, Question, Subject  # noqa: E402

TRACK = "gaoxiang"
MODULE_CODE = "gx_case"

# ---------------------------------------------------------------- 编号与分值标记
# `问题1（10分）` `问题2(12分)`
PROB_SCORE = re.compile(r"问题\s*(\d+)\s*[（(]\s*(\d{1,2})\s*分\s*[)）]")
# 只匹配 `问题N`（可能后带分值，也可能后跟「答案：」）
PROB_HEAD = re.compile(r"问题\s*(\d+)\s*(?:[（(]\s*(\d{1,2})\s*分\s*[)）])?\s*(?:答案)?\s*[:：]?")
# 小问分值：`问题1（10分）` `（5分）`
SCORE_RE = re.compile(r"[（(]\s*(\d{1,2})\s*分\s*[)）]")
# 编号段：`一、` `（1）` `①` `1.`
SEG_CN = re.compile(r"(?:^|(?<=[。；;\n]))\s*([一二三四五六七八九十])\s*[、.．]\s*")
SEG_PAREN = re.compile(r"(?:^|(?<=[。；;\n])|(?<=\s))\s*[（(]\s*(\d{1,2})\s*[)）]\s*")
SEG_ARABIC = re.compile(r"(?:^|(?<=[。；;\n])|(?<=[\s（(]))\s*(\d{1,2})\s*[.．、]\s*")
SEG_CIRCLED = re.compile(r"[①②③④⑤⑥⑦⑧⑨⑩]")
# 行内分值标注 `（2分）`：不是分条标记，拆点时要去掉
INLINE_SCORE = re.compile(r"[（(]\s*\d{1,2}(?:\.\d)?\s*分\s*[)）]")
# 段首词：这些词开头的句子各自是一个采分点
LEAD_WORDS = (
    "首先", "其次", "接着", "然后", "最后", "再者", "另外", "此外",
    "第一", "第二", "第三", "第四", "第五", "第六", "第七", "第八",
)
LEAD_RE = re.compile(r"(?:(?<=[。；;])|(?<=^))\s*(" + "|".join(LEAD_WORDS) + ")")
# 答案里的分值标注：`【备注：范围和质量各6分，每分2条…】`
NOTE_RE = re.compile(r"[【\[]([^\]】]{0,120}分[^\]】]{0,120})[】\]]")

SYSTEM = (
    "你是软考（信息系统项目管理师）案例分析阅卷专家。"
    "给定一道案例分析小问的**参考答案**，请把它重写为可逐条判分的**采分点**。\n"
    "要求：\n"
    "1. 只输出 JSON 数组，形如 [\"要点1\", \"要点2\", ...]，每条 15~80 字；\n"
    "2. 每条只描述「写到这个内容才算答到」，不要复述案例原文，不要写「参考答案」字样；\n"
    "3. 条数控制在 3~6 条，与该小问的分值匹配；\n"
    "4. 不要 markdown 代码块、不要解释文字。\n"
)

MAX_POINTS = 8
CONCURRENCY = 6


def _clean(t: str) -> str:
    t = re.sub(r"\s+", " ", (t or "").strip())
    return t.strip(" ，。；;、")


def _slice(text: str, marks: list[re.Match], min_len: int = 6) -> list[str]:
    out: list[str] = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        seg = _clean(text[m.end(): end])
        if len(seg) >= min_len:
            out.append(seg)
    return out


def _split_by_cn(text: str) -> list[str]:
    return _slice(text, list(SEG_CN.finditer(text)), min_len=4)


def _split_by_paren(text: str) -> list[str]:
    # 编号项可以很短（「(1)识别。」），只要不是空的就留下
    return _slice(text, list(SEG_PAREN.finditer(text)), min_len=2)


def _split_by_arabic(text: str) -> list[str]:
    return _slice(text, list(SEG_ARABIC.finditer(text)), min_len=4)


def _split_by_circled(text: str) -> list[str]:
    """`①…②…` 分条。"""
    idx = [m.start() for m in SEG_CIRCLED.finditer(text)]
    if len(idx) < 2:
        return []
    out = []
    for i, s in enumerate(idx):
        e = idx[i + 1] if i + 1 < len(idx) else len(text)
        seg = _clean(text[s + 1: e])
        if len(seg) >= 5:
            out.append(seg)
    return out


def _split_by_lead(text: str) -> list[str]:
    """按「首先/其次/接着…」段首词切成采分点。"""
    hits = list(LEAD_RE.finditer(text))
    if len(hits) < 2:
        return []
    return _slice(text, hits, min_len=8)


def _split_by_semicolon(text: str) -> list[str]:
    """按 `；` 切（分号是中文参考答案里最常见的分条符号）。"""
    parts = [_clean(p) for p in text.split("；")]
    return [p for p in parts if len(p) >= 12]


def _split_by_sentence(text: str) -> list[str]:
    """按 `。` 切（整句就是一条要点）。"""
    parts = [_clean(p) for p in re.split(r"[。．]", text)]
    return [p for p in parts if len(p) >= 14]


def split_points(text: str) -> list[str]:
    """把一块参考答案拆成采分点条目（规则优先）。"""
    t = (text or "").strip()
    if not t or t.startswith("图片"):
        return []
    t = t.replace("\\n", "\n")
    # 去掉「参考答案：」「问题1答案：」这类前缀噪声
    t = re.sub(r"^问题\s*\d+\s*(?:[（(]\s*\d+\s*分\s*[)）])?\s*(?:参考答案|答案)?\s*[:：]?\s*", "", t)
    # 行内分值标注不是内容，去掉（否则「（1）xxx（2分）」这类会被误当成条目内容）
    t = INLINE_SCORE.sub("", t)
    for fn in (
        _split_by_cn, _split_by_paren, _split_by_circled, _split_by_arabic,
        _split_by_lead, _split_by_semicolon, _split_by_sentence,
    ):
        out = fn(t)
        if len(out) >= 2:
            return out[:MAX_POINTS]
    return []


class Block:
    """一道题里的一小问。"""

    __slots__ = ("label", "score", "stem", "answer")

    def __init__(self, label: str, score: float, stem: str, answer: str):
        self.label = label
        self.score = score
        self.stem = stem
        self.answer = answer

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<Block {self.label} {self.score}分>"


def _scan_blocks(text: str) -> list[tuple[str, float | None, str]]:
    """把文本按 `问题N` 切成 (label, score, chunk)。"""
    if not text:
        return []
    out: list[tuple[str, float | None, str]] = []
    matches = list(PROB_HEAD.finditer(text))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        score = float(m.group(2)) if m.group(2) else None
        chunk = text[m.end(): end].strip()
        # 「问题1」后面紧跟的是内容而不是新问题 → 不算块起点
        out.append((m.group(1), score, chunk))
    # 过滤掉空块（题干是「问题1」后面又跟「问题2」，中间无内容）
    return [b for b in out if b[2] or len(out) == 1]


def split_blocks(q: Question) -> list[Block]:
    """把一条案例题切成小问块。

    题干与答案都可能带 `问题N` 标记（题干还可能带 `（X分）`）：
      * 答案**没有**分块标记 → 整题一块（题干 + 整段答案），分值取 q.score；
      * 答案**有**分块标记 → 题干/答案按**问题编号**配对，题干优先，
        每块的分值优先取题面标注 `（X分）`；
      * 重建题（`raw.sub_label` 有值）本来就是「一题一小问」，不再拆，
        分值直接用 q.score（重建时已按题面分摊好）。
    """
    stem = (q.stem or "").strip()
    answer = (q.answer or "").strip()

    if (q.raw or {}).get("sub_label"):
        return [Block(str((q.raw or {}).get("sub_label")), float(q.score or 0.0), stem, answer)]

    ans_map = _merge_blocks(_scan_blocks(answer))
    if not ans_map:
        return [Block("全题", float(q.score or 0.0), stem, answer)]

    stem_map = _merge_blocks(_scan_blocks(stem))
    labels = list(stem_map) or list(ans_map)
    blocks: list[Block] = []
    for label in labels:
        s_b, a_b = stem_map.get(label), ans_map.get(label)
        score = None
        for cand in (s_b, a_b):
            if cand and cand[1] is not None:
                score = cand[1]
                break
        blocks.append(
            Block(
                f"问题{label}",
                float(score) if score is not None else 0.0,
                (s_b[2] if s_b else "") or (a_b[2] if a_b else "") or "",
                (a_b[2] if a_b else "") or (s_b[2] if s_b else "") or "",
            )
        )
    # 分值缺失的块：把剩余分值平摊
    known = sum(b.score for b in blocks if b.score > 0)
    missing = [b for b in blocks if b.score <= 0]
    if missing:
        total = float(q.score or 0.0)
        rest = max(total - known, 0.0)
        each = round(rest / len(missing), 1)
        for b in missing:
            b.score = each
    return blocks


def _merge_blocks(parts: list[tuple[str, float | None, str]]) -> dict[str, tuple[str, float | None, str]]:
    """同一问题编号可能被多个标记切碎（「问题1」+「问题1（5分）」）→ 合并，保留有分值的那段。"""
    out: dict[str, tuple[str, float | None, str]] = {}
    for label, score, chunk in parts:
        if label in out:
            prev_label, prev_score, prev_chunk = out[label]
            merged_score = prev_score if prev_score is not None else score
            merged_chunk = (prev_chunk + chunk) if prev_chunk else chunk
            out[label] = (prev_label, merged_score, merged_chunk)
        else:
            out[label] = (label, score, chunk)
    return out


def _declared_total(q: Question) -> float:
    """这道题的总分。

    * 重建题 → q.score（重建时已按题面分摊）；
    * 原始题 → 题干/答案里 `问题N（X分）` 标注之和（≥2 处才采信），
      否则退到单个分值标注，最后才用 q.score。
    """
    if (q.raw or {}).get("sub_label"):
        return float(q.score or 0.0)
    for text in (q.stem or "", q.answer or ""):
        marks = PROB_SCORE.findall(text)
        if len(marks) >= 2:
            return round(sum(float(m[1]) for m in marks), 1)
    m = SCORE_RE.search(q.stem or "")
    if m:
        return float(m.group(1))
    m = SCORE_RE.search(q.answer or "")
    if m:
        return float(m.group(1))
    return float(q.score or 0.0)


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
    """把该小问的满分按条数均分（保留一位小数，最后一条补齐）。

    **过长的采分点先按句切小**（`split_point`）—— 宁可多点少分，
    也不要给 AI 阅卷一句被硬切的残句。
    """
    if not points or total <= 0:
        return []
    flat: list[str] = []
    for p in points:
        flat.extend(split_point(p, 200))
    if not flat:
        return []
    n = len(flat)
    per = round(total / n, 1)
    vals = [per] * n
    vals[-1] = round(total - per * (n - 1), 1)
    return [{"point": p, "score": v} for p, v in zip(flat, vals)]


def build_rubric_text(q: Question, blocks: list[Block], items: list[dict]) -> str:
    title = (q.raw or {}).get("case_title") or (q.stem or "")[:40]
    total = round(sum(b.score for b in blocks), 1)
    lines = [
        f"软考信息系统项目管理师案例分析《{title}》（本题合计 {total:g} 分）逐条采分点评分细则。",
        "按下列采分点逐条对照给分（写到的点给分，没写到的点不给分；同一点写得多不额外加分，按该点分值封顶）。",
        "",
        "【采分点】",
    ]
    idx = 0
    for b in blocks:
        mine = [it for it in items if it.get("block") == b.label]
        if not mine:
            continue
        lines.append(f"— {b.label}（{b.score:g} 分）—")
        for it in mine:
            idx += 1
            lines.append(f"{idx}. （{it['score']} 分）{it['point']}")
    lines += [
        "",
        "【总体评分档次】",
        "85%以上 = 绝大多数采分点都写到且论述到位；",
        "70%-85% = 主要采分点写到，个别点遗漏或论述偏浅；",
        "55%-70% = 只写到部分采分点，或虽有要点但缺乏结合案例的具体分析；",
        "55%以下 = 跑题、结构混乱或内容单薄。",
        "",
        "【通用扣分项】（与采分点并行检查，命中即扣）",
        "跑题（所答与该小问无关）→ 直接判 55% 以下；",
        "只写通用理论、没有结合案例给出的具体场景/数据/角色 → 该点只给一半分；",
        "出现明显错误的管理术语或前后矛盾 → 该点不给分并在评语里指出。",
    ]
    return "\n".join(lines)


async def llm_points(stem: str, answer: str, cfg: dict) -> list[str]:
    text = (answer or "")[:2500]
    prompt = (
        f"案例小问题干：{(stem or '')[:300]}\n\n"
        f"参考答案：\n{text}\n\n"
        "请输出 JSON 数组（3~6 条采分点）。"
    )
    try:
        out = await chat_complete(
            [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
            cfg, temperature=0.2, timeout=180,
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


async def build_one(q: Question, cfg: dict, use_llm: bool) -> tuple[list[dict], bool]:
    """返回 (采分点 items, 是否走了 LLM)。"""
    blocks = split_blocks(q)
    items: list[dict] = []
    llm_used = False
    for b in blocks:
        pts = split_points(b.answer)
        if len(pts) < 2 and use_llm and llm_ready(cfg):
            got = await llm_points(b.stem, b.answer, cfg)
            if len(got) >= 2:
                pts = got
                llm_used = True
        if len(pts) < 2:
            continue
        for it in allocate(pts, b.score):
            it["block"] = b.label
            items.append(it)
    return items, llm_used


async def main(dry: bool, only: int | None, use_llm: bool, rebuild: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == MODULE_CODE)
        )
        qs = session.scalars(select(Question).where(Question.module_id == mod.id)).all()
        if only:
            qs = [q for q in qs if q.id == only]
        todo = [q for q in qs if rebuild or not (q.raw or {}).get("rubric_text")]
        print(f"案例题 {len(qs)} 道；待生成 rubric {len(todo)} 道")

        # ---- 第 1 步：先修分值 ----
        # 原始题（结构化题库导入）的 score 字段是「按 75 分摊出来的占位值」
        # （18.8 / 25 / 37.5 / 75），与题面标注的真实分值不符。
        # 必须**先**修分值再拆采分点，否则 rubric 里的分值合计会跟着旧值走，
        # 出现「题目 10 分、采分点合计 18.8 分」的自相矛盾。
        fixed_score = 0
        for q in qs:
            declared = _declared_total(q)
            if declared > 0 and abs(float(q.score or 0) - declared) > 0.05:
                q.score = declared
                fixed_score += 1
        print(f"按题面标注修正分值 {fixed_score} 道")

        # ---- 第 2 步：拆采分点 ----
        cfg = get_llm_config(session)
        sem = asyncio.Semaphore(CONCURRENCY)
        results: dict[int, tuple[list[dict], bool]] = {}

        async def worker(q: Question):
            async with sem:
                results[q.id] = await build_one(q, cfg, use_llm)

        await asyncio.gather(*(worker(q) for q in todo))

        rule_ok = llm_used = 0
        for q in todo:
            items, used = results.get(q.id, ([], False))
            if used:
                llm_used += 1
            if not items:
                continue
            blocks = split_blocks(q)
            raw = dict(q.raw or {})
            raw["rubric_points"] = items
            raw["rubric_text"] = build_rubric_text(q, blocks, items)
            q.raw = raw
            rule_ok += 1

        print(f"生成 rubric {rule_ok} 道（其中 LLM 兜底 {llm_used} 道）")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", type=int)
    ap.add_argument("--no-llm", action="store_true", help="只用规则，不调 LLM")
    ap.add_argument("--rebuild", action="store_true", help="重算已有 rubric")
    args = ap.parse_args()
    asyncio.run(main(args.dry, args.only, not args.no_llm, args.rebuild))
