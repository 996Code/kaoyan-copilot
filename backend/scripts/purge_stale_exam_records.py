"""清理「题目换代后残留」的失效模考记录。

背景：案例/论文卷重建会删旧题建新题，引用旧题的模考记录（exam_records）
连同作答一起失去依据，但记录本身还在 → 报告页出现
「总分 30 / 卷面 75，但一题都没有、分区 0 / 75」的自相矛盾页面。

判据见 app/core/question_rebuild.py::purge_stale_exam_records：
已交卷 + 无作答 + 该卷题目全部是交卷之后才建的（= 换了代）。

用法（backend 目录）：.venv/bin/python -I scripts/purge_stale_exam_records.py [--dry] [--track gaoxiang]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import purge_stale_exam_records  # noqa: E402


def main(dry: bool, track: str | None) -> None:
    with SessionLocal() as session:
        dead = purge_stale_exam_records(session, track=track)
        print(f"清理失效模考记录 {len(dead)} 条" + (f"：{dead}" if dead else ""))
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--track", default=None, help="只清理该考试域（kaoyan/gaoxiang/chuji/gongkao）")
    args = ap.parse_args()
    main(args.dry, args.track)
