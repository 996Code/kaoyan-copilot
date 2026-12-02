"""交卷后主观题自动批改（后台任务）：逐题 LLM 判分，进度与结果写回 exam_records。

幂等可重入：批改过的题走 ai_cache 直接命中；用于交卷触发与服务重启后的卡死自愈重拉。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.grading import grade_answer, rubric_for
from app.core.llm import llm_ready
from app.core.settings_store import get_llm_config
from app.models import AnswerRecord, ExamRecord, Question

# 视为「批改卡死」的时间阈值（超时后轮询端点会重新拉起本任务）；
# 一卷最多 4 道主观题 × 60s 级 LLM 调用，留足余量
GRADING_STALE_SECONDS = 10 * 60


def _touch(rec: ExamRecord) -> None:
    """显式刷新 updated_at（PG now() 取事务开始时间，异步长等待下滞后会误触卡死检测）。"""
    from datetime import datetime, timezone

    rec.updated_at = datetime.now(timezone.utc)


def _paper_questions(session, paper_id: int) -> list[Question]:
    from app.models import PaperQuestion, PaperSection

    return list(
        session.scalars(
            select(Question)
            .join(PaperQuestion, PaperQuestion.question_id == Question.id)
            .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
            .where(PaperSection.paper_id == paper_id)
        ).all()
    )


def grading_is_stale(rec: ExamRecord) -> bool:
    updated = rec.updated_at
    if updated is None:
        return False
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    age = (datetime.now(timezone.utc) - updated).total_seconds()
    return age > GRADING_STALE_SECONDS


def subjective_targets(session, rec: ExamRecord) -> list[tuple[Question, AnswerRecord]]:
    """已作答且可批改（有评分档次）的主观题。"""
    questions = _paper_questions(session, rec.paper_id)
    rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    targets = []
    for q in questions:
        if q.qtype == "single_choice":
            continue
        row = rows.get(q.id)
        if row is None or row.answer is None or str(row.answer).strip() == "":
            continue
        if rubric_for(q) is None:
            continue
        targets.append((q, row))
    return targets


async def auto_grade_exam(exam_id: int) -> None:
    """后台自动批改一整卷的主观题。"""
    with SessionLocal() as session:
        rec = session.get(ExamRecord, exam_id)
        if rec is None or rec.status != "submitted":
            return
        if rec.grading_status in ("done", "partial"):
            return  # 已完成/部分完成不重跑（partial 的缺题由报告页手动补批）

        targets = subjective_targets(session, rec)
        if not targets:
            rec.grading_status = "none"
            _touch(rec)
            session.commit()
            return

        rec.grading_status = "grading"
        _touch(rec)
        session.commit()

        cfg = get_llm_config(session)
        if not llm_ready(cfg):
            rec.grading_status = "failed"
            _touch(rec)
            session.commit()
            return

        earned = 0.0
        total = 0.0
        failures = 0
        for q, row in targets:
            try:
                await grade_answer(session, rec.id, q, row, cfg)
                session.commit()  # 逐题提交：中断不丢已批进度
                earned += float(row.score or 0)
            except Exception:  # noqa: BLE001 单题失败不拖垮整卷
                session.rollback()
                failures += 1
            total += float(q.score or 0)

        rec.subjective_score = round(earned, 1)
        rec.subjective_total = round(total, 1)
        if failures == 0:
            rec.grading_status = "done"
        elif earned > 0 or failures < len(targets):
            rec.grading_status = "partial"
        else:
            rec.grading_status = "failed"
        _touch(rec)
        session.commit()
