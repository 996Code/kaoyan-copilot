"""AI 出卷：创建后台生成任务、轮询进度、查看生成历史。"""

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.core.paper_gen import build_units, run_generation
from app.models import PaperGenJob
from app.models.user import User

router = APIRouter(prefix="/api/ai-paper", tags=["ai-paper"])

ALLOWED_MODULES = {
    "gz199": {"math", "logic", "writing"},
    "en2": {"cloze", "reading", "translation", "writing"},
}

# 任务卡死自愈阈值：超过该时长无进度更新视为中断（服务重启等）；
# 单个生成单元最长约 8 分钟无更新，留足余量
JOB_STALE_SECONDS = 30 * 60


class GenIn(BaseModel):
    subject: str
    mode: str = "full"  # full / partial
    difficulty: str = "standard"  # basic / standard / advanced
    modules: list[str] = []
    focus_weak: bool = False  # 按用户错题考点分布定向命制


def _job_dict(job: PaperGenJob, paper: dict | None = None) -> dict:
    return {
        "id": job.id,
        "subject": job.subject_code,
        "params": job.params,
        "status": job.status,
        "progress": job.progress,
        "stage": job.stage,
        "error": job.error,
        "paper_id": job.paper_id,
        "question_count": job.question_count,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "paper": paper,
    }


def _paper_brief(session: Session, job: PaperGenJob) -> dict | None:
    from app.models import Paper

    if job.paper_id is None:
        return None
    p = session.get(Paper, job.paper_id)
    if p is None:
        return None
    return {
        "id": p.id,
        "name": p.name,
        "year": p.year,
        "total_score": float(p.total_score) if p.total_score else None,
        "duration_minutes": p.duration_minutes,
    }


def _is_stale(job: PaperGenJob) -> bool:
    updated = job.updated_at
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - updated).total_seconds() > JOB_STALE_SECONDS


@router.post("/jobs")
async def create_job(
    body: GenIn, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    if body.subject not in ALLOWED_MODULES:
        raise HTTPException(status_code=400, detail="科目不合法")
    if body.mode not in ("full", "partial"):
        raise HTTPException(status_code=400, detail="卷型不合法")
    if body.difficulty not in ("basic", "standard", "advanced"):
        raise HTTPException(status_code=400, detail="难度不合法")

    modules = body.modules or []
    if body.mode == "partial":
        if not modules:
            raise HTTPException(status_code=400, detail="专项卷至少选择一个模块")
        allowed = ALLOWED_MODULES[body.subject]
        if not set(modules) <= allowed:
            raise HTTPException(status_code=400, detail="模块选择不合法")

    # 同一用户同时只允许一个进行中的任务（省 token，避免重复点击）
    running = session.scalar(
        select(PaperGenJob).where(
            PaperGenJob.user_id == user.id,
            PaperGenJob.status.in_(("queued", "generating")),
        )
    )
    if running is not None:
        if _is_stale(running):
            running.status = "failed"
            running.error = "生成超时中断（可能服务重启），请重新生成"
            session.commit()
        else:
            raise HTTPException(status_code=409, detail="已有生成任务进行中，请等待完成")

    try:
        units, _duration = build_units(body.subject, body.mode, modules)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    job = PaperGenJob(
        user_id=user.id,
        subject_code=body.subject,
        params={
            "mode": body.mode, "difficulty": body.difficulty,
            "modules": modules, "focus_weak": body.focus_weak,
        },
        status="queued",
        stage="排队中…",
    )
    session.add(job)
    session.commit()
    session.refresh(job)

    asyncio.create_task(run_generation(job.id))
    return _job_dict(job)


@router.get("/jobs")
def list_jobs(user: User = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.scalars(
        select(PaperGenJob)
        .where(PaperGenJob.user_id == user.id)
        .order_by(PaperGenJob.id.desc())
        .limit(20)
    ).all()
    out = []
    for job in rows:
        # 卡死任务标记失败（服务重启导致的孤儿任务）
        if job.status in ("queued", "generating") and _is_stale(job):
            job.status = "failed"
            job.error = "生成超时中断（可能服务重启），请重新生成"
            session.commit()
        out.append(_job_dict(job, _paper_brief(session, job)))
    return out


@router.get("/jobs/{job_id}")
def get_job(job_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    job = session.get(PaperGenJob, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=404, detail="任务不存在")
    if job.status in ("queued", "generating") and _is_stale(job):
        job.status = "failed"
        job.error = "生成超时中断（可能服务重启），请重新生成"
        session.commit()
    return _job_dict(job, _paper_brief(session, job))
