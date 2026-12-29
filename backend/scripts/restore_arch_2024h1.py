"""把架构师 2024 上半年这一场的数据恢复到备份快照（修复脚本用）。

用法（backend 目录）：
    .venv/bin/python -I scripts/restore_arch_2024h1.py /tmp/arch2024h1_backup/backup.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    PaperQuestion,
    Question,
    QuestionGroup,
    question_knowledge_point,
)

BACKUP = Path("/tmp/arch2024h1_backup/backup.json")


def main(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    with SessionLocal() as s:
        # 1) 删掉当前这一场的一切（题 + 题组 + 卷内条目）
        cur = s.scalars(
            select(Question).where(
                Question.source_note.like("ruankao:architect:real-2024年上半年-%")
            )
        ).all()
        cur_ids = [q.id for q in cur]
        if cur_ids:
            s.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(cur_ids)))
            s.execute(
                delete(question_knowledge_point).where(
                    question_knowledge_point.c.question_id.in_(cur_ids)
                )
            )
            s.query(Question).filter(Question.id.in_(cur_ids)).delete(
                synchronize_session=False
            )
        # 题组：按标题清掉脚本新建的
        gs = s.scalars(
            select(QuestionGroup).where(
                QuestionGroup.title.in_(
                    ["阅读以下材料，回答第 69-70 题", "阅读以下段落，回答第 71-75 题"]
                )
            )
        ).all()
        for g in gs:
            s.query(Question).filter(Question.group_id == g.id).delete(
                synchronize_session=False
            )
            s.delete(g)
        s.flush()

        # 2) 还原题组（必须先于题目 —— questions.group_id 有外键）
        for row in data["groups"]:
            row = dict(row)
            row.pop("created_at", None)
            row.pop("updated_at", None)
            s.add(QuestionGroup(**row))
        s.flush()

        # 3) 还原题目
        for row in data["questions"]:
            row = dict(row)
            row.pop("created_at", None)
            row.pop("updated_at", None)
            q = Question(**row)
            s.add(q)
        s.flush()

        # 4) 还原卷内条目
        for row in data["paper_questions"]:
            row = dict(row)
            row.pop("created_at", None)
            row.pop("updated_at", None)
            s.add(PaperQuestion(**row))
        s.commit()
        print(
            f"已恢复：题目 {len(data['questions'])} · 题组 {len(data['groups'])} · "
            f"卷内条目 {len(data['paper_questions'])}"
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else BACKUP)
