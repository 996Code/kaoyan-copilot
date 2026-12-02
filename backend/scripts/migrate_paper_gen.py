"""AI 出卷 + 自动批改迁移：
1. 建 paper_gen_jobs 表（出卷后台任务）；
2. exam_records 补主观题批改列（grading_status / subjective_score / subjective_total）。

幂等，可重复执行。用法：python -I scripts/migrate_paper_gen.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.db import engine  # noqa: E402
from app.models import Base, PaperGenJob  # noqa: E402


def main() -> None:
    Base.metadata.create_all(engine, tables=[PaperGenJob.__table__])
    print("[migrate] paper_gen_jobs 表已就绪")
    with engine.begin() as conn:
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS grading_status VARCHAR(16) NOT NULL DEFAULT 'none'"
        ))
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS subjective_score NUMERIC(6,1)"
        ))
        conn.execute(text(
            "ALTER TABLE exam_records ADD COLUMN IF NOT EXISTS subjective_total NUMERIC(6,1)"
        ))
    print("[migrate] exam_records 批改状态列已就绪（存量卷默认 none=未自动批改）")


if __name__ == "__main__":
    main()
