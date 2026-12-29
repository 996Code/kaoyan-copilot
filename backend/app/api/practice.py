"""专项练习：按科目/模块/年份抽题，即时判分（主观题留待 P2 LLM 批改）。"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.core.grading_objective import grade, is_objective, score_for
from app.models import AnswerRecord, FavoriteQuestion, Module, Question, Subject
from app.models.user import User

router = APIRouter(prefix="/api/practice", tags=["practice"])


def _is_answered(answer) -> bool:
    """这次作答算不算「答了」。

    多选题的作答是**数组**（["A","C"]）→ 空数组 [] 既不是 None 也不是 ""，
    用字符串判空会把「一个都没选」当成作答 → 空选被记成错题 + 打进 FSRS。
    """
    if answer is None:
        return False
    if isinstance(answer, (list, tuple, set)):
        return len(answer) > 0
    return str(answer).strip() != ""


@router.get("/questions")
def questions(
    subject: str | None = None,
    module: str | None = None,
    year: int | None = None,
    min_number: int | None = None,
    max_number: int | None = None,
    favorite: bool = False,
    limit: int = 20,
    random: bool = True,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    stmt = select(Question).where(
        # 专项练习只抽真题入库的题，AI 生成卷的题走模考（保持题库纯净）
        or_(Question.source_note.is_(None), Question.source_note != "AI 生成"),
    )
    if favorite:
        # 收藏题模式：只从用户收藏名单里抽（模块/年份条件仍可叠加）
        fav_ids = select(FavoriteQuestion.question_id).where(
            FavoriteQuestion.user_id == user.id
        )
        stmt = stmt.where(Question.id.in_(fav_ids))
    if subject and module:
        mod = session.scalar(
            select(Module)
            .join(Subject, Module.subject_id == Subject.id)
            .where(Subject.code == subject, Module.code == module)
        )
        if mod is None:
            raise HTTPException(status_code=404, detail="模块不存在")
        stmt = stmt.where(Question.module_id == mod.id)
    if not favorite and not (subject and module):
        raise HTTPException(status_code=400, detail="请指定科目模块或收藏筛选")
    if year:
        stmt = stmt.where(Question.year == year)
    if min_number is not None:
        stmt = stmt.where(Question.number >= min_number)
    if max_number is not None:
        stmt = stmt.where(Question.number <= max_number)
    if random:
        stmt = stmt.order_by(func.random())
    else:
        stmt = stmt.order_by(Question.year.desc(), Question.number)
    stmt = stmt.limit(min(limit, 100))
    rows = session.scalars(stmt).all()

    out = []
    for q in rows:
        d = {
            "id": q.id,
            "number": q.number,
            "year": q.year,
            "qtype": q.qtype,
            "stem": q.stem,
            "stem_format": q.stem_format,
            "options": q.options,
            "score": float(q.score) if q.score is not None else None,
            "disputed": bool((q.raw or {}).get("answer_disputed")),
            "group_title": None,
            "group_material": None,
            "group_options": None,
            "group_image": None,
            "group_gtype": None,
        }
        if q.group is not None:
            d["group_title"] = q.group.title
            d["group_material"] = q.group.material
            d["group_options"] = q.group.options
            d["group_image"] = q.group.material_image
            d["group_gtype"] = (q.group.extra or {}).get("gtype")
        out.append(d)
    return out


class CheckIn(BaseModel):
    question_id: int
    answer: object  # 字母或文本


@router.post("/check")
def check(body: CheckIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    q = session.get(Question, body.question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    correct = None
    earned = 0.0
    detail = ""
    partial = False
    correct_answer = None
    if is_objective(q.qtype):
        res = grade(q, body.answer)
        correct = res.is_correct
        _, earned = score_for(q, body.answer)
        detail = res.detail
        partial = res.partial
        correct_answer = res.correct_answer
        if _is_answered(body.answer):
            # FSRS 联动：答对推进记忆，答错建卡+Again（空答不算错）
            from app.core.srs import apply_question_answer

            apply_question_answer(session, user.id, q.id, correct)
            if correct is False:
                from app.api.wrongbook import record_wrong

                record_wrong(session, user.id, q.id)

    session.add(
        AnswerRecord(
            user_id=user.id,
            question_id=q.id,
            answer=body.answer,
            is_correct=correct,
            score=(earned if correct is not None else 0.0),
            source="practice",
        )
    )
    session.commit()

    return {
        "correct": correct,  # None = 主观题无法自动判定
        "correct_answer": correct_answer,
        "analysis": q.analysis,
        "structured": q.structured_analysis,
        "kps": [kp.name for kp in q.knowledge_points] if q.knowledge_points else [],
        "disputed": bool((q.raw or {}).get("answer_disputed")),
        "score": earned,
        "detail": detail,
        "partial": partial,
    }
