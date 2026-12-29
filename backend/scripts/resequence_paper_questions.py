"""重排卷内条目顺序（paper_questions.sort），去掉删题后留下的空洞。

背景（2026-12-24）
-----------------
删掉冗余题（`dedupe_paper_questions.py`）后，卷里的 `sort` 会留空洞
（如 1..67, 69..79）——答题卡的格子按 sort 排，空洞会让某一格永远对不上
任何一题（实测：网规 2023 下半年第 68 格是空的）。

这个脚本把所有卷的 `sort` 重排为 1..N（按现有 sort 顺序）。

用法（backend 目录）：
    .venv/bin/python -I scripts/resequence_paper_questions.py            # 审计
    .venv/bin/python -I scripts/resequence_paper_questions.py --apply    # 落库
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Paper, PaperQuestion, PaperSection  # noqa: E402


def main(apply: bool = True) -> None:
    fixed = 0
    with SessionLocal() as s:
        rows = s.execute(
            select(PaperQuestion, PaperSection, Paper)
            .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
            .join(Paper, PaperSection.paper_id == Paper.id)
        ).all()
        by_section: dict[int, list] = defaultdict(list)
        for pq, sec, p in rows:
            by_section[sec.id].append((pq, sec, p))
        for sec_id, items in by_section.items():
            items.sort(key=lambda t: (t[0].sort or 0))
            sorts = [pq.sort for pq, _s, _p in items]
            if sorts == list(range(1, len(items) + 1)):
                continue
            # **只看有空洞的**（sort 不连续）——英二/管综的分区编号是**整卷连续**
            # （分区 2 的题是 21..40，因为前面还有别的分区），重排会把跨分区的
            # 题号体系打乱。
            contiguous = all(
                sorts[i + 1] == sorts[i] + 1 for i in range(len(sorts) - 1)
            )
            if contiguous:
                continue
            name = items[0][2].name
            print(
                f"[{name}] 分区 {sec_id}：{len(items)} 题 · sort {sorts[:3]}…{sorts[-3:]}"
                f" → 重排为 1..{len(items)}"
            )
            for i, (pq, _s, _p) in enumerate(items, 1):
                pq.sort = i
            fixed += 1
        if apply:
            s.commit()
            print(f"\n已重排 {fixed} 个分区")
        else:
            print(f"\n需重排 {fixed} 个分区（加 --apply 落库）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
