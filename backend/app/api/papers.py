from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.models import Paper, PaperQuestion, PaperSection, Subject
from app.api.serialize import load_paper_payload

router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.get("")
def list_papers(subject: str, session: Session = Depends(get_session)):
    # AI 生成的模拟卷走 /api/ai-paper/jobs 自己的列表，不混入真题年份选择
    rows = session.execute(
        select(Paper, func.count(func.distinct(PaperSection.id)), func.count(func.distinct(PaperQuestion.id)))
        .join(Subject, Paper.subject_id == Subject.id)
        .outerjoin(PaperSection, PaperSection.paper_id == Paper.id)
        .outerjoin(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
        .where(Subject.code == subject, or_(Paper.source.is_(None), Paper.source != "ai"))
        .group_by(Paper.id)
        .order_by(Paper.year.desc())
    ).all()
    return [
        {
            "id": p.id,
            "year": p.year,
            "name": p.name,
            "total_score": float(p.total_score) if p.total_score else None,
            "duration_minutes": p.duration_minutes,
            "question_count": qn,
        }
        for p, _, qn in rows
    ]


@router.get("/{paper_id}")
def paper_detail(paper_id: int, session: Session = Depends(get_session)):
    payload = load_paper_payload(session, paper_id, include_answers=False)
    if payload is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    return payload
