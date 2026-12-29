"""高项主观卷（案例分析 / 论文）的卷面满分按考试语义修正。

背景（2026-12-16）：
  高项三块的卷面满分口径完全不同，导入器一律写 75 是不对的：
    ① 综合知识：75 分制单选，每题 1 分 → 录到 53 题就是 53 分（**真缺卷**，
       卷面满分保持 75 不动，缺卷在模考页标「源卷收录不全」）；
    ② 案例分析：90 分钟，**3 个案例选 2 个**，每个案例 75 分 → 该块满分 **150**；
    ③ 论文：150 分钟，**N 道选 1 道**，每道 75 分 → 该块满分 **75**。

  这两种主观卷在库里是「候选题集合」——卷里挂着全部候选题（有的卷收了 23 个案例），
  学生只挑题作答。所以卷面满分要按考试口径给，不能按「所有题分值之和」给
  （那会变成 1725 分，超过全卷 225 分的总分）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_paper_totals.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models.catalog import Subject  # noqa: E402
from app.models.paper import Paper, PaperQuestion, PaperSection  # noqa: E402
from app.models.question import Question  # noqa: E402

TRACK = "gaoxiang"
# 各块满分（考试口径）：案例分析 3 选 2 × 75 分 = 150；论文 N 选 1 × 75 分 = 75
BLOCK_TOTAL = {"案例分析": 150.0, "论文": 75.0}


def main(dry: bool) -> None:
    with SessionLocal() as session:
        sub = session.scalar(select(Subject).where(Subject.track == TRACK))
        if sub is None:
            print("没找到高项科目")
            return
        papers = session.scalars(select(Paper).where(Paper.subject_id == sub.id)).all()
        changed = 0
        for p in papers:
            target = None
            for block, total in BLOCK_TOTAL.items():
                if block in (p.name or ""):
                    target = total
                    break
            if target is None:
                continue  # 客观卷（综合知识）：卷面满分就是 75，不动
            if p.total_score is None or abs(float(p.total_score) - target) > 0.05:
                p.total_score = target
                changed += 1
        print(f"主观卷卷面满分按考试口径修正：{changed} 套")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
