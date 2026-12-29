"""为高项论文题生成**逐题**的采分点评分细则（rubric）。

背景（2026-12-17）：
  论文题的 `answer` 存的是「写作要点」（上游整理的采分点框架），但评分档次
  `RUBRICS[("essay", "gaoxiang_paper")]` 是**通用**的（背景10/理论25/结合25/结构15），
  没有落到该题的具体采分点上 → LLM 批改时只能按通用维度泛泛打分，
  报告页给出的「维度评语」与该题实际要求不对齐。

本脚本：把每篇论文的写作要点拆成**逐条采分点**（每点给建议分值，合计 75），
写入 `question.raw.rubric_points`，并把「逐题 rubric 文本」写进 `question.raw.rubric_text`；
`grading.rubric_for()` 优先读 `rubric_text`（逐题细则），没有才回落到通用档次。

采分点拆分用规则（写作要点的编号段「1. … 2. … 3. …」）优先，
LLM 只在规则拆不出（没有编号段）时兜底。

用法（backend 目录）：
  .venv/bin/python -I scripts/build_gaoxiang_essay_rubric.py [--dry] [--only 643318]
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
TOTAL = 75
# 写作要点里的编号段：「1. …」「2、…」「（1）…」等
SEG = re.compile(r"(?:^|(?<=[\s。；;！!？?])|(?<=[\n]))(\d{1,2})\s*[.、，,]\s*(?=\S)")
# 中文数字编号段：`一、项目背景：…` `二、理论论述：…`（另一种上游排版）
SEG_CN = re.compile(r"(?:^|(?<=[。；;！!？?])|(?<=[\n]))([一二三四五六七八九十])\s*[、.．]\s*(?=\S)")
# 论文结构四段（按官方评分维度给出固定配比，采分点按段落归属分配）
STRUCT = [
    ("项目背景与本人角色", 10),
    ("相关理论论述", 25),
    ("结合项目实际的展开", 25),
    ("结构与行文", 15),
]


def split_points(points_text: str) -> list[str]:
    """把写作要点拆成条目列表。

    写作要点的常见形态（上游整理的采分点框架）：
      ① 带编号段：`1. 背景… 2. 理论… 3. 结合项目…`
      ② 连续句式：`首先概述项目背景，确立…。其次，详述…预期目标，包括…。接着，结合项目实例，分析…。`
         —— 段首词（首先/其次/接着/然后/最后/再者/另外）就是采分点的分界
      ③ 换行/分号分隔的长段

    规则拆不出时才交给 LLM。
    """
    text = (points_text or "").replace("\\n", "\n")
    if not text.strip():
        return []
    for seg_re in (SEG, SEG_CN):
        marks = list(seg_re.finditer(text))
        if len(marks) >= 2:
            out = []
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                seg = text[m.end(): end].strip(" \n、。;；")
                if len(seg) >= 8:
                    out.append(seg)
            if out:
                return out
    # 段首词分界（中文写作要点的典型形态）
    out = _split_by_lead(text)
    if len(out) >= 2:
        return out
    # 规则拆不出 → 按换行/分号粗切
    parts = [p.strip(" \n、。;；") for p in re.split(r"[\n；;]+", text) if len(p.strip()) >= 8]
    return parts


# 段首词：这些词开头的句子各自是一个采分点
LEAD_WORDS = ("首先", "其次", "接着", "然后", "最后", "再者", "另外", "此外",
               "第一", "第二", "第三", "第四", "第五", "第六", "第七", "第八")
LEAD_RE = re.compile(r"(?:(?<=[。；;])|(?<=^))\s*(" + "|".join(LEAD_WORDS) + r")")


def _split_by_lead(text: str) -> list[str]:
    """按「首先/其次/接着…」段首词把写作要点切成采分点。"""
    hits = list(LEAD_RE.finditer(text))
    if len(hits) < 2:
        return []
    out: list[str] = []
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        seg = text[m.start(): end].strip(" \n、。;；")
        if len(seg) >= 8:
            out.append(seg)
    return out


def split_point(text: str, limit: int = 220) -> list[str]:
    """采分点过长 → **按句末切成子采分点**（不切半句，也不丢内容）。

    实现收敛到 `app/core/rubric_split.py`（**唯一事实源**）。

    旧实现自己写的切句正则 `[^。！？；\n]*[。！？；]?[^。！？；\n]*` 是
    **贪婪**的 —— 句末标点会被下一段正文吞掉，于是「按句切」从来没切过，
    最后落到 `buf[:limit]` 的硬截断兜底（全库审计：45 条 ≥215 字的采分点
    里 35 条句中被砍断）。
    """
    return split_points_by_length(text, limit)


def allocate(points: list[str]) -> list[dict]:
    """把 75 分按「条数」均分到各采分点（保留一位小数，最后一条补齐）。

    **过长的采分点先按句切小**（`split_point`）—— 宁可多点少分，
    也不要给 AI 阅卷一句被硬切的残句。
    """
    if not points:
        return []
    flat: list[str] = []
    for p in points:
        flat.extend(split_point(p))
    if not flat:
        return []
    per = round(TOTAL / len(flat), 1)
    vals = [per] * len(flat)
    vals[-1] = round(TOTAL - per * (len(flat) - 1), 1)
    return [{"point": p, "score": v} for p, v in zip(flat, vals)]


def build_rubric_text(q: Question, items: list[dict]) -> str:
    """逐题评分细则文本（喂给 LLM 判分）。"""
    title = (q.raw or {}).get("title") or (q.stem or "")[:40]
    lines = [
        f"软考信息系统项目管理师论文《{title}》（满分 {TOTAL} 分）逐条采分点评分细则。",
        "按下列采分点逐条对照给分（学生写到的点给分，没写到的点不给分；同一点写得多不额外加分，只按该点分值封顶）。",
        "",
        "【采分点】",
    ]
    for i, it in enumerate(items, start=1):
        lines.append(f"{i}. （{it['score']} 分）{it['point']}")
    lines += [
        "",
        "【总体评分档次】",
        "85%以上 = 绝大多数采分点都写到且论述到位；",
        "70%-85% = 主要采分点写到，个别点遗漏或论述偏浅；",
        "55%-70% = 只写到部分采分点，或虽有要点但缺乏项目实际细节；",
        "55%以下 = 跑题、结构混乱或内容单薄。",
        "",
        "【通用扣分项】（与采分点并行检查，命中即扣）",
        "跑题（所写主题与论文论题不符）→ 直接判 55% 以下；",
        "把采分点原样抄写、没有结合本人项目的具体做法与数据 → 该点只给一半分；",
        "出现明显错误的管理术语或数字矛盾 → 该点不给分并在评语里指出。",
    ]
    return "\n".join(lines)


async def llm_points(q: Question, cfg: dict) -> list[str]:
    """LLM 兜底：把写作要点重写成条目化采分点。"""
    text = (q.answer or "")[:2500]
    prompt = (
        "下面是软考高项论文题的「写作要点」。请把它重写为 4~7 条**可逐条判分**的采分点，"
        "每条以「内容要点：应该写到什么程度」的形式表述，不要写「参考答案原文」式的长段。\n"
        "只输出 JSON 数组，形如 [\"要点1\", \"要点2\", ...]，每条 20~80 字，不要 markdown 代码块。\n\n"
        f"写作要点：\n{text}"
    )
    try:
        out = await chat_complete(
            [{"role": "system", "content": "你是软考阅卷专家助手。"},
             {"role": "user", "content": prompt}],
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


async def main(dry: bool, only: int | None) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        em = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == "gx_essay")
        )
        qs = session.scalars(select(Question).where(Question.module_id == em.id)).all()
        if only:
            qs = [q for q in qs if q.id == only]
        print(f"论文题 {len(qs)} 道")
        cfg = get_llm_config(session)
        rule_ok = 0
        llm_used = 0
        for q in qs:
            points = split_points(q.answer or "")
            if len(points) < 2:
                if not llm_ready(cfg):
                    print(f"  q={q.id} 规则拆不出且 LLM 未配置，跳过")
                    continue
                points = await llm_points(q, cfg)
                llm_used += 1
                if not points:
                    print(f"  q={q.id} LLM 也没拆出，跳过")
                    continue
            else:
                rule_ok += 1
            items = allocate(points)
            raw = dict(q.raw or {})
            raw["rubric_points"] = items
            raw["rubric_text"] = build_rubric_text(q, items)
            q.raw = raw
        print(f"规则拆出 {rule_ok} 道，LLM 兜底 {llm_used} 道")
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
    args = ap.parse_args()
    asyncio.run(main(args.dry, args.only))
