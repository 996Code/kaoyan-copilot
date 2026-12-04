"""收藏题：用户手动标记重点题，练习/错题/报告共用一份收藏名单。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.models import FavoriteQuestion, Question
from app.models.user import User

router = APIRouter(prefix="/api/favorites", tags=["favorites"])


@router.get("")
def list_favorites(
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    rows = session.scalars(
        select(FavoriteQuestion.question_id)
        .where(FavoriteQuestion.user_id == user.id)
        .order_by(FavoriteQuestion.created_at.desc())
    ).all()
    return rows


@router.post("/{question_id}")
def toggle_favorite(
    question_id: int,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    if session.get(Question, question_id) is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    row = session.get(FavoriteQuestion, {"user_id": user.id, "question_id": question_id})
    if row is not None:
        session.delete(row)
        favorited = False
    else:
        session.add(FavoriteQuestion(user_id=user.id, question_id=question_id))
        favorited = True
    session.commit()
    return {"favorited": favorited}
