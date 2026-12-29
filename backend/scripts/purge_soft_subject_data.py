"""重导软考某科目前，先把「用户作答数据」从该科目上摘下来（幂等）。

背景（2026-12-24）
-----------------
`import_soft_exams.py --reset` 会先删该科目的题，但 `questions` 被
`answer_records` / `wrong_items` / `favorite_questions` 外键引用 →
删题时直接 `ForeignKeyViolation`（实测：683027 被 answer_records 引用）。

本脚本把该科目题目上的**用户作答数据**（作答记录、错题、收藏）删掉，
让重导能跑通。数据是本机开发测试环境的试验数据（用户自己做的题），
不影响题库本身。

用法（backend 目录）：
    .venv/bin/python -I scripts/purge_soft_subject_data.py analyst
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AnswerRecord,
    ExamRecord,
    FavoriteQuestion,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
    WrongItem,
)


def main(code: str) -> None:
    with SessionLocal() as s:
        sub = s.scalar(select(Subject).where(Subject.code == code))
        if sub is None:
            raise SystemExit(f"科目不存在：{code}")
        mod_ids = list(s.scalars(select(Module.id).where(Module.subject_id == sub.id)).all())
        qids = (
            list(s.scalars(select(Question.id).where(Question.module_id.in_(mod_ids))).all())
            if mod_ids
            else []
        )
        paper_ids = list(s.scalars(select(Paper.id).where(Paper.subject_id == sub.id)).all())
        sec_ids = (
            list(s.scalars(select(PaperSection.id).where(PaperSection.paper_id.in_(paper_ids))).all())
            if paper_ids
            else []
        )
        print(f"科目 {code}：题 {len(qids)} · 卷 {len(paper_ids)} · 分区 {len(sec_ids)}")
        if not qids:
            print("该科目没有题目，无需清理")
            return

        # 1) 模考记录（引用卷）
        exams = (
            list(s.scalars(select(ExamRecord.id).where(ExamRecord.paper_id.in_(paper_ids))).all())
            if paper_ids
            else []
        )
        if exams:
            s.execute(delete(AnswerRecord).where(AnswerRecord.exam_id.in_(exams)))
            s.execute(delete(ExamRecord).where(ExamRecord.id.in_(exams)))
        # 2) 作答记录（题）
        n_ar = s.execute(
            delete(AnswerRecord).where(AnswerRecord.question_id.in_(qids))
        ).rowcount
        # 3) 错题
        n_wi = s.execute(delete(WrongItem).where(WrongItem.question_id.in_(qids))).rowcount
        # 4) 收藏
        n_fq = s.execute(
            delete(FavoriteQuestion).where(FavoriteQuestion.question_id.in_(qids))
        ).rowcount
        s.commit()
        print(
            f"已清理：模考记录 {len(exams)} · 作答记录 {n_ar} · 错题 {n_wi} · 收藏 {n_fq}"
        )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "analyst")
