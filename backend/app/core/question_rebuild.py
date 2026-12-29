"""重建题目时的关联清理。

背景：案例/论文卷重建是「删旧题 → 建新题」。旧题一删，它上面的作答记录
（answer_records）随之失效，但**考试记录（exam_records）还在**，里面存着
objective/subjective 的分数 → 报告页会出现「总分 30 / 卷面 75，但一题都没有、
分区 0 / 75」的矛盾展示（分数是上一代题目算出来的，已无法复现）。

处理口径：**题目换代 = 旧模考记录失去依据 → 整条删除**（连同其作答记录）。
这比留一份看不懂的旧成绩更诚实。
"""

from __future__ import annotations

from datetime import timezone

from sqlalchemy import delete, select

from app.models import (
    AnswerRecord,
    ExamRecord,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)


def purge_exam_records_for_questions(session, question_ids) -> int:
    """删除引用了（即将被重建的）题目的考试记录。返回删除的记录数。

    只处理挂在模考上的作答（exam_id 非空）；专项练习（exam_id 为 NULL）
    是「反复练同一题」的记录，题目换代后仍然有效 → 不动。
    """
    qids = [int(q) for q in (question_ids or [])]
    if not qids:
        return 0
    exam_ids = {
        eid
        for eid in session.scalars(
            select(AnswerRecord.exam_id).where(
                AnswerRecord.question_id.in_(qids),
                AnswerRecord.exam_id.isnot(None),
            )
        ).all()
        if eid is not None
    }
    if not exam_ids:
        return 0
    session.execute(delete(AnswerRecord).where(AnswerRecord.exam_id.in_(exam_ids)))
    session.execute(delete(ExamRecord).where(ExamRecord.id.in_(exam_ids)))
    return len(exam_ids)


def purge_exam_records_for_paper(session, paper_id: int) -> int:
    """删除某张卷的全部模考记录（题目换代后，这条卷上的任何记录都失效）。

    重建脚本会把卷里的题**整卷换掉** → 该卷上已交卷的成绩无法复现、
    进行中的作答也无处落地 → 整条记录（含作答）删除比留半截更干净。
    返回删除的记录数。
    """
    exam_ids = [
        eid
        for eid in session.scalars(
            select(ExamRecord.id).where(ExamRecord.paper_id == paper_id)
        ).all()
    ]
    if not exam_ids:
        return 0
    session.execute(delete(AnswerRecord).where(AnswerRecord.exam_id.in_(exam_ids)))
    session.execute(delete(ExamRecord).where(ExamRecord.id.in_(exam_ids)))
    return len(exam_ids)


def purge_stale_exam_records(session, track: str | None = None) -> list[int]:
    """清理「题目换代后残留」的失效考试记录。

    判据（三条同时成立才算失效）：
      1. 已交卷；
      2. 没有任何作答记录（题目被重建删掉了，作答一并没了）；
      3. 该卷现在的**所有题目**都是在这条记录交卷之后才创建的
         —— 说明记录当时答的是上一代题目，题目换代后这卷成绩已无法复现。

    正常的「空白交卷」不会被误删：那些卷的题目创建时间早于交卷时间。
    """
    from sqlalchemy import or_

    stmt = select(ExamRecord.id, ExamRecord.paper_id, ExamRecord.submitted_at).where(
        ExamRecord.status == "submitted"
    )
    if track:
        stmt = stmt.join(Paper, Paper.id == ExamRecord.paper_id).join(
            Subject, Subject.id == Paper.subject_id
        ).where(Subject.track == track)

    dead: list[int] = []
    for eid, paper_id, submitted_at in session.execute(stmt).all():
        has_answers = session.scalar(
            select(AnswerRecord.id).where(AnswerRecord.exam_id == eid).limit(1)
        )
        if has_answers is not None:
            continue
        q_times = session.execute(
            select(Question.created_at)
            .join(PaperQuestion, PaperQuestion.question_id == Question.id)
            .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
            .where(PaperSection.paper_id == paper_id)
        ).all()
        if not q_times:
            continue  # 卷里一题都没有（空卷），不是换代造成的
        created = [t[0] for t in q_times if t[0] is not None]
        if not created:
            continue
        newest = max(created)
        if submitted_at is None:
            continue
        if newest.tzinfo is None:
            newest = newest.replace(tzinfo=timezone.utc)
        sub = submitted_at
        if sub.tzinfo is None:
            sub = sub.replace(tzinfo=timezone.utc)
        if newest > sub:
            dead.append(eid)

    if dead:
        session.execute(delete(AnswerRecord).where(AnswerRecord.exam_id.in_(dead)))
        session.execute(delete(ExamRecord).where(ExamRecord.id.in_(dead)))
    return dead

