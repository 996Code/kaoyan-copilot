"""考点掌握度：按考点的答题正确率与未消灭错题数（AI 卷题目带考点标注）。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.models import AnswerRecord, KnowledgePoint, Module, Question, Subject, WrongItem
from app.models.question import question_knowledge_point
from app.models.user import User

router = APIRouter(prefix="/api/kp", tags=["kp"])


@router.get("/stats")
def stats(subject: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """按考点统计：答题数/答对数/正确率/未消灭错题数，正确率升序（薄弱在前）。"""
    kp_cols = (
        select(
            KnowledgePoint.id.label("kp_id"),
            KnowledgePoint.name.label("name"),
            KnowledgePoint.description.label("desc"),
        )
        .join(Module, KnowledgePoint.module_id == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
        .where(Subject.code == subject)
        .subquery()
    )

    answered = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("attempted"),
            func.sum(cast(AnswerRecord.is_correct, Integer)).label("correct"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .where(AnswerRecord.user_id == user.id)
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )

    wrong_open = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("wrong_open"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(WrongItem, WrongItem.question_id == Question.id)
        .where(WrongItem.user_id == user.id, WrongItem.mastered.is_(False))
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )

    # 合法性交给 subjects 表（新考试域 gaoxiang 等自动放行），白名单不再硬编码
    legal = session.scalar(select(Subject.id).where(Subject.code == subject))
    if legal is None:
        raise HTTPException(status_code=400, detail="科目不合法")

    rows = session.execute(
        select(
            kp_cols.c.name,
            func.coalesce(answered.c.attempted, 0),
            func.coalesce(answered.c.correct, 0),
            func.coalesce(wrong_open.c.wrong_open, 0),
            kp_cols.c.desc,
        )
        .outerjoin(answered, answered.c.kp_id == kp_cols.c.kp_id)
        .outerjoin(wrong_open, wrong_open.c.kp_id == kp_cols.c.kp_id)
        .order_by(func.coalesce(answered.c.correct, 0) * 1.0 / func.nullif(func.coalesce(answered.c.attempted, 0), 0), kp_cols.c.name)
    ).all()

    out = []
    for name, attempted, correct, wrong, desc in rows:
        out.append({
            "name": name,
            "attempted": int(attempted),
            "correct": int(correct),
            "accuracy": round(int(correct) / attempted, 3) if attempted else None,
            "wrong_open": int(wrong),
            "desc": desc,
        })
    return out
