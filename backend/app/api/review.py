"""复习中心：混合卡片队列（错题卡 + 单词卡）与作答。按用户隔离。"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, or_, true, false
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.core.srs import (
    RATING_AGAIN, RATING_EASY, RATING_GOOD, RATING_HARD,
    review,
)
from app.models import Question, ReviewCard
from app.models.knowledge import KnowledgeCard
from app.models.user import User
from app.models.word import Word

router = APIRouter(prefix="/api/review", tags=["review"])


def _card_payload(session: Session, row: ReviewCard) -> dict:
    base = {
        "card_id": row.id,
        "card_type": row.card_type,
        "due": row.due,
        "state": row.state,
        "reps": row.reps,
        "lapses": row.lapses,
    }
    if row.card_type == "wrong_question":
        q = session.get(Question, row.ref_id)
        if q is None:
            return {**base, "missing": True}
        return {
            **base,
            "question": {
                "id": q.id, "number": q.number, "year": q.year, "qtype": q.qtype,
                "stem": q.stem, "options": q.options,
                "analysis": q.analysis, "structured": q.structured_analysis, "disputed": bool((q.raw or {}).get("answer_disputed")),
                "group_title": q.group.title if q.group else None,
                "group_material": q.group.material if q.group else None,
                "group_options": q.group.options if q.group else None,
                "group_image": q.group.material_image if q.group else None,
            },
        }
    if row.card_type == "knowledge":
        k = session.get(KnowledgeCard, row.ref_id)
        if k is None:
            return {**base, "missing": True}
        return {
            **base,
            "knowledge": {
                "id": k.id, "title": k.title, "back": k.back,
                "category": k.category, "module_name": k.module_name,
            },
        }
    w = session.get(Word, row.ref_id)
    if w is None:
        return {**base, "missing": True}
    ex = (w.examples or [{}])[0]
    return {
        **base,
        "word": {
            "id": w.id, "headword": w.headword, "phonetic": w.phonetic,
            "definition": w.definition, "example": ex.get("sentence"),
            "example_translation": ex.get("translation"),
        },
    }


def _wrong_track_filter(session, track: str | None):
    """错题卡按考试域过滤：返回 ref_id 子查询；track 为空/考研域（全部错题都是考研）返回 None 不过滤。

    高项域错题卡 ref_id 指向 gaoxiang 科目的题目；考研域错题同理。"""
    if not track:
        return None
    from app.models import Module, Question, Subject

    return select(Question.id).join(Module, Question.module_id == Module.id).join(
        Subject, Module.subject_id == Subject.id
    ).where(Subject.track == track)


def _scoped(session: Session, user_id: int):
    return select(ReviewCard).where(ReviewCard.user_id == user_id)


@router.get("/queue")
def queue(
    limit: int = 30,
    card_type: str | None = None,
    track: str | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    now = datetime.now(timezone.utc)
    # 错题卡按考试域过滤（word/knowledge 卡是考研域专属，天然无高项数据）
    wrong_filter = _wrong_track_filter(session, track)
    stmt = _scoped(session, user.id).where(ReviewCard.due <= now)
    if card_type:
        stmt = stmt.where(ReviewCard.card_type == card_type)
        if card_type == "wrong_question" and wrong_filter is not None:
            stmt = stmt.where(ReviewCard.ref_id.in_(wrong_filter))
    elif track == "gaoxiang":
        # 高项域：只有本域错题卡（单词/知识卡是考研域专属）
        stmt = stmt.where(ReviewCard.card_type == "wrong_question")
        if wrong_filter is not None:
            stmt = stmt.where(ReviewCard.ref_id.in_(wrong_filter))
    elif wrong_filter is not None:
        # 考研域：单词/知识卡全保留，错题卡只留本域
        stmt = stmt.where(
            or_(
                ReviewCard.card_type != "wrong_question",
                ReviewCard.ref_id.in_(wrong_filter),
            )
        )
    stmt = stmt.order_by(ReviewCard.due).limit(min(limit, 100))
    rows = session.scalars(stmt).all()
    payloads = [_card_payload(session, r) for r in rows]

    due_counts = {"wrong_question": 0, "word": 0, "knowledge": 0}
    for ct in due_counts:
        cstmt = _scoped(session, user.id).where(
            ReviewCard.due <= now, ReviewCard.card_type == ct
        )
        if ct == "wrong_question" and wrong_filter is not None:
            cstmt = cstmt.where(ReviewCard.ref_id.in_(wrong_filter))
        if track == "gaoxiang" and ct != "wrong_question":
            cstmt = cstmt.where(false())
        due_counts[ct] = len(session.scalars(cstmt).all())
    return {
        "cards": [p for p in payloads if not p.get("missing")],
        "due_counts": due_counts,
    }


@router.get("/stats")
def stats(user: User = Depends(current_user), session: Session = Depends(get_session)):
    now = datetime.now(timezone.utc)
    total = {"wrong_question": 0, "word": 0, "knowledge": 0}
    due = {"wrong_question": 0, "word": 0, "knowledge": 0}
    for ct in total:
        total[ct] = len(
            session.scalars(_scoped(session, user.id).where(ReviewCard.card_type == ct)).all()
        )
        due[ct] = len(
            session.scalars(
                _scoped(session, user.id).where(
                    ReviewCard.card_type == ct, ReviewCard.due <= now
                )
            ).all()
        )
    return {"total": total, "due": due}


@router.get("/forecast")
def forecast(days: int = 7, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """未来 N 天复习压力预测：每天到期量（按卡片类型分）。"""
    now = datetime.now(timezone.utc)
    rows = session.scalars(
        _scoped(session, user.id).where(ReviewCard.due <= now + __import__("datetime").timedelta(days=days))
    ).all()
    by_date: dict = {}
    for r in rows:
        d = r.due.astimezone().strftime("%m-%d")
        slot = by_date.setdefault(d, {"wrong_question": 0, "word": 0, "knowledge": 0, "date": d})
        slot[r.card_type] = slot.get(r.card_type, 0) + 1
    out = []
    for i in range(days):
        d = (now + __import__("datetime").timedelta(days=i)).astimezone().strftime("%m-%d")
        slot = by_date.get(d) or {"date": d, "wrong_question": 0, "word": 0, "knowledge": 0}
        slot["total"] = slot["wrong_question"] + slot["word"] + slot["knowledge"]
        out.append(slot)
    return out


class AnswerIn(BaseModel):
    card_id: int
    rating: int  # 1-4
    source: str = "manual"


@router.post("/answer")
def answer(body: AnswerIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if body.rating not in (RATING_AGAIN, RATING_HARD, RATING_GOOD, RATING_EASY):
        raise HTTPException(status_code=400, detail="rating 取值 1-4")
    row = session.get(ReviewCard, body.card_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="卡片不存在")
    review(session, user.id, row.card_type, row.ref_id, body.rating, body.source)
    session.commit()
    session.refresh(row)
    return {"card_id": row.id, "new_due": row.due, "state": row.state}


class AnswerQuestionIn(BaseModel):
    card_id: int
    answer: object


@router.post("/answer_question")
def answer_question(
    body: AnswerQuestionIn, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    """错题卡复习：作答自动判分并映射评分（对=Good，错=Again）。"""
    row = session.get(ReviewCard, body.card_id)
    if row is None or row.user_id != user.id or row.card_type != "wrong_question":
        raise HTTPException(status_code=404, detail="错题卡不存在")
    q = session.get(Question, row.ref_id)
    if q is None:
        raise HTTPException(status_code=410, detail="该题已失效（题库重置），卡片将在下轮清理")
    correct = (
        body.answer is not None
        and str(body.answer).strip().upper() == str(q.answer).strip().upper()
    )
    review(session, user.id, "wrong_question", row.ref_id, RATING_GOOD if correct else RATING_AGAIN, "manual")
    session.commit()
    session.refresh(row)
    return {
        "correct": correct,
        "correct_answer": q.answer,
        "analysis": q.analysis,
        "structured": q.structured_analysis,
        "new_due": row.due,
    }
