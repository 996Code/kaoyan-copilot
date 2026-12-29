"""系统管理（仅 admin）：用户管理、LLM 配置、考试日期、系统统计。"""

import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.auth import hash_password, require_admin
from app.core.db import get_session
from app.core.llm import chat_complete, llm_ready
from app.core.settings_store import (
    EXAM_DATE_PREFIX,
    LLM_KEYS,
    get_exam_dates,
    get_llm_config,
    mask_key,
    set_many,
)
from app.core.tracks import TRACKS, exam_date_for, invalidate_exam_date_cache
from app.models import (
    AiCache, AnswerRecord, ExamRecord, Paper, Question, ReviewCard, ReviewLog, Subject,
    WrongItem,
)
from app.models.user import User
from app.models.word import Word

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


# ---------- 用户管理 ----------

@router.get("/users")
def list_users(session: Session = Depends(get_session)):
    users = session.scalars(select(User).order_by(User.id)).all()
    out = []
    for u in users:
        exams = session.scalar(
            select(func.count(ExamRecord.id)).where(
                ExamRecord.user_id == u.id, ExamRecord.status == "submitted"
            )
        )
        ans = session.execute(
            select(func.count(), func.sum(func.cast(AnswerRecord.is_correct, __import__("sqlalchemy").Integer)))
            .where(AnswerRecord.user_id == u.id, AnswerRecord.is_correct.is_not(None))
        ).one()
        answers, correct = int(ans[0]), int(ans[1] or 0)
        wrong_active = session.scalar(
            select(func.count(WrongItem.id)).where(
                WrongItem.user_id == u.id, WrongItem.mastered.is_(False)
            )
        )
        cards = session.scalar(
            select(func.count(ReviewCard.id)).where(ReviewCard.user_id == u.id)
        )
        words = session.scalar(
            select(func.count(ReviewCard.id)).where(
                ReviewCard.user_id == u.id, ReviewCard.card_type == "word"
            )
        )
        last_exam = session.scalar(
            select(func.max(ExamRecord.started_at)).where(ExamRecord.user_id == u.id)
        )
        last_answer = session.scalar(
            select(func.max(AnswerRecord.created_at)).where(AnswerRecord.user_id == u.id)
        )
        last_active = max(filter(None, [last_exam, last_answer]), default=None)
        out.append(
            {
                "id": u.id,
                "username": u.username,
                "is_admin": bool(u.is_admin),
                "created_at": u.created_at,
                "exams": exams,
                "answers": answers,
                "accuracy": round(correct / answers * 100) if answers else None,
                "wrong_active": wrong_active,
                "cards": cards,
                "words_learned": words,
                "last_active": last_active,
            }
        )
    return out


class ResetPasswordIn(BaseModel):
    password: str = Field(min_length=4, max_length=64)


@router.post("/users/{user_id}/reset_password")
def reset_password(user_id: int, body: ResetPasswordIn, session: Session = Depends(get_session)):
    u = session.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    u.password_hash = hash_password(body.password)
    u.token_version = (u.token_version or 0) + 1  # 使该用户已签发令牌全部失效
    session.commit()
    return {"ok": True, "username": u.username}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_admin), session: Session = Depends(get_session)):
    u = session.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.is_admin:
        raise HTTPException(status_code=400, detail="不能删除管理员账号")
    # 级联清理该用户全部数据（题目/试卷等全局数据不动）
    card_ids = select(ReviewCard.id).where(ReviewCard.user_id == user_id)
    session.execute(delete(ReviewLog).where(ReviewLog.card_id.in_(card_ids)))
    session.execute(delete(ReviewCard).where(ReviewCard.user_id == user_id))
    session.execute(delete(WrongItem).where(WrongItem.user_id == user_id))
    session.execute(delete(AnswerRecord).where(AnswerRecord.user_id == user_id))
    session.execute(delete(ExamRecord).where(ExamRecord.user_id == user_id))
    session.delete(u)
    session.commit()
    return {"ok": True, "deleted": u.username}


# ---------- LLM 配置 ----------

@router.get("/settings")
def get_settings(session: Session = Depends(get_session)):
    cfg = get_llm_config(session)
    return {
        "llm_base_url": cfg["llm_base_url"],
        "llm_model": cfg["llm_model"],
        "llm_api_key_masked": mask_key(cfg["llm_api_key"]),
        "llm_ready": llm_ready(cfg),
    }


class SettingsIn(BaseModel):
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""  # 留空表示保持不变


@router.put("/settings")
def put_settings(body: SettingsIn, session: Session = Depends(get_session)):
    values = {"llm_base_url": body.llm_base_url.strip(), "llm_model": body.llm_model.strip()}
    if body.llm_api_key.strip():
        values["llm_api_key"] = body.llm_api_key.strip()
    set_many(session, values)
    return get_settings(session)


@router.post("/settings/test")
async def test_llm(session: Session = Depends(get_session)):
    import time

    cfg = get_llm_config(session)
    if not llm_ready(cfg):
        return {"ok": False, "error": "配置不完整（base_url / api_key / model 缺一不可）"}
    t0 = time.time()
    try:
        reply = await chat_complete(
            [{"role": "user", "content": "回复两个字：收到"}], cfg, temperature=0, timeout=20
        )
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return {"ok": True, "latency_ms": int((time.time() - t0) * 1000), "reply": (reply or "").strip()[:50]}


# ---------- 考试日期（按域配置） ----------

@router.get("/exam-dates")
def get_exam_dates_admin(session: Session = Depends(get_session)):
    """各考试域的考试日期。

    - `configured`：后台显式配置过的（system_settings 里 `exam_date_<域key>`）
    - `current`：实际生效的日期（后台配置 > 代码登记 > 全局默认）
    """
    configured = get_exam_dates(session)
    items = []
    for key, cfg in TRACKS.items():
        items.append({
            "key": key,
            "name": cfg.name,
            "short": cfg.short,
            "configured": configured.get(key, ""),
            "current": exam_date_for(key) or "",
        })
    return {"items": items}


class ExamDateIn(BaseModel):
    track: str
    exam_date: str = Field("", max_length=10)


@router.put("/exam-dates")
def put_exam_dates(body: ExamDateIn, session: Session = Depends(get_session)):
    """设置某个域的考试日期；传空串表示清除该域的后台配置（回落到代码默认值）。"""
    key = (body.track or "").strip()
    if key not in TRACKS:
        raise HTTPException(status_code=400, detail=f"未知考试域：{key}")
    raw = (body.exam_date or "").strip()
    if raw:
        # `date.fromisoformat` 在 3.11+ 接受 "20261219" 这类紧凑格式 → 会被原样入库，
        # 前端拿到后按 ISO 解析会失败。这里只收 YYYY-MM-DD。
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            raise HTTPException(status_code=400, detail="日期格式须为 YYYY-MM-DD")
        try:
            date.fromisoformat(raw)
        except ValueError:
            raise HTTPException(status_code=400, detail="日期格式须为 YYYY-MM-DD")
    set_many(session, {f"{EXAM_DATE_PREFIX}{key}": raw})
    session.commit()
    # 考试日期有 30 秒进程内缓存 → 后台改完要立即生效（产品承诺「改动即生效」）
    invalidate_exam_date_cache(key)
    return get_exam_dates_admin(session)


# ---------- 系统统计 ----------

@router.get("/stats")
def system_stats(session: Session = Depends(get_session)):
    def count(stmt):
        return session.scalar(select(func.count()).select_from(stmt))

    return {
        "users": count(User),
        "subjects": count(Subject),
        "papers": count(Paper),
        "questions": count(Question),
        "words": count(Word),
        "exams_submitted": session.scalar(
            select(func.count(ExamRecord.id)).where(ExamRecord.status == "submitted")
        ),
        "answers": count(AnswerRecord),
        "review_cards": count(ReviewCard),
        "ai_cache": count(AiCache),
        "llm_ready": llm_ready(get_llm_config(session)),
    }
