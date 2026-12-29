"""高项「综合知识」真题卷体检：每卷题数、题号范围、缺号列表。

用途：重建前后对比「缺号」是否补齐、题号是否连续。

用法（backend 目录）：
    .venv/bin/python -I scripts/stats_gaoxiang_papers.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

TRACK = "gaoxiang"
BLOCK = "综合知识"
FULL = 75
# 期次名：2021年上半年 / 2023年下半年 第1批次 / 2026年上半年 第二批次
TERM_RE = re.compile(r"^\d{4}年(上半年|下半年)( 第\d批次| 第一批次| 第二批次)?$")


def main() -> None:
    with SessionLocal() as s:
        subject = s.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        papers = s.scalars(
            select(Paper).where(Paper.subject_id == subject.id, Paper.source == "ruankao")
        ).all()
        rows: list[tuple[str, list[int]]] = []
        for p in papers:
            if not (p.name or "").endswith(BLOCK):
                continue
            term = (p.name or "").replace(f" {BLOCK}", "").strip()
            if not TERM_RE.match(term):
                continue
            section = s.scalar(select(PaperSection).where(PaperSection.paper_id == p.id))
            if section is None:
                continue
            nums = s.scalars(
                select(Question.number)
                .join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .where(PaperQuestion.section_id == section.id)
            ).all()
            rows.append((term, sorted(int(n) for n in nums if n is not None)))

    total = sum(len(n) for _, n in rows)
    print(f"高项「{BLOCK}」真题卷：{len(rows)} 卷 / 合计 {total} 题\n")
    print(f"{'期次':<26}{'题数':>5}{'题号范围':>12}   缺号")
    print("-" * 100)
    for term, nums in sorted(rows):
        mx = max(nums) if nums else 0
        missing = [i for i in range(1, mx + 1) if i not in set(nums)]
        tail = [i for i in range(mx + 1, FULL + 1)]
        note = ("缺号 " + ",".join(map(str, missing))) if missing else "无缺号"
        if tail:
            note += f"（卷尾缺 {len(tail)} 题：{tail[0]}~{tail[-1]}）"
        print(f"{term:<26}{len(nums):>5}{f'{min(nums)}-{mx}':>12}   {note}")


if __name__ == "__main__":
    main()
