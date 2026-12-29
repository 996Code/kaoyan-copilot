"""交卷后主观题自动批改（后台任务）：逐题 LLM 判分，进度与结果写回 exam_records。

幂等可重入：批改过的题走 ai_cache 直接命中；用于交卷触发与服务重启后的卡死自愈重拉。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.grading import grade_answer, rubric_for
from app.core.grading_objective import is_objective
from app.core.llm import llm_ready
from app.core.scores import round_score, sum_scores
from app.core.settings_store import get_llm_config
from app.models import AnswerRecord, ExamRecord, Question

# 视为「批改卡死」的时间阈值（超时后轮询端点会重新拉起本任务）。
# 会计职称一卷有 20+ 道计算/简答主观题，逐题 LLM 判分每题 10~60s，
# 一整卷可能跑十几分钟——阈值必须大于「一卷批完」的耗时，否则会被误判卡死而重复拉起。
GRADING_STALE_SECONDS = 45 * 60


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


def subjective_scope(session, rec: ExamRecord) -> list[Question]:
    """本次考试**全部**可批改的主观题（不分是否作答）。

    分母口径：主观题满分 = 本卷生效候选里所有主观题的分值之和（高项案例 = 75），
    与客观题的 objective_total、以及报告页分区表的「主观题 X / 75」保持同一口径。
    （早期版本只把「已作答」的题累加成分母 → 报告页出现「总分 1 / 75」却写
    「主观题 AI 评分 1 / 6.4」的自相矛盾。）
    """
    from app.core.paper_choice import effective_question_ids

    questions = _paper_questions(session, rec.paper_id)
    allowed = effective_question_ids(session, rec)
    if allowed:
        questions = [q for q in questions if q.id in allowed]
    return [
        q
        for q in questions
        if not is_objective(q.qtype) and rubric_for(q) is not None
    ]


def subjective_targets(session, rec: ExamRecord) -> list[tuple[Question, AnswerRecord]]:
    """已作答且可批改（有评分档次）的主观题。"""
    questions = subjective_scope(session, rec)
    rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    targets = []
    for q in questions:
        row = rows.get(q.id)
        if row is None or row.answer is None or str(row.answer).strip() == "":
            continue
        targets.append((q, row))
    return targets


def refresh_subjective_totals(session, rec: ExamRecord) -> None:
    """重算本卷主观题得分/满分（手动补批后调用）。

    * 得分 = 所有生效主观题已批分的总和（未批的记 0）
    * 满分 = 所有生效主观题的分值之和（与卷面满分同口径）

    分数统一走 ``scores.round_score``（1 位小数、四舍五入）：逐题得分在
    落库时已取整，这里再取整一次，保证「卷面总分 = 各题得分之和」。
    """
    scope = subjective_scope(session, rec)
    rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    earned = sum_scores(rows[q.id].score for q in scope if q.id in rows)
    rec.subjective_score = round_score(earned)
    rec.subjective_total = sum_scores(float(q.score or 0) for q in scope)


async def auto_grade_exam(exam_id: int, force: bool = False) -> None:
    """后台自动批改一整卷的主观题。

    `force=True` 时忽略「已批完就跳过」的短路（用户手动点了「重新批改全部」）。
    """
    with SessionLocal() as session:
        rec = session.get(ExamRecord, exam_id)
        if rec is None or rec.status != "submitted":
            return
        if not force and rec.grading_status in ("done", "partial"):
            return  # 已完成/部分完成不重跑（partial 的缺题由报告页手动补批）

        targets = subjective_targets(session, rec)
        scope = subjective_scope(session, rec)
        # 分母 = 本卷所有主观题（不论是否作答）的分值之和 → 与卷面满分同口径
        scope_total = sum_scores(float(q.score or 0) for q in scope)
        if not targets:
            rec.grading_status = "none"
            rec.subjective_score = 0.0
            rec.subjective_total = round_score(scope_total)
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

        failures = 0
        for q, row in targets:
            try:
                await grade_answer(session, rec.id, q, row, cfg)
                session.commit()  # 逐题提交：中断不丢已批进度
            except Exception:  # noqa: BLE001 单题失败不拖垮整卷
                session.rollback()
                failures += 1

        # 得分：从答题记录回读（失败题没有分数 → 记 0），不累加避免中途回滚污染
        rows = {
            r.question_id: r
            for r in session.scalars(
                select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
            ).all()
        }
        earned = sum_scores(rows[q.id].score for q in scope if q.id in rows)
        rec.subjective_score = round_score(earned)
        rec.subjective_total = round_score(scope_total)
        if failures == 0:
            rec.grading_status = "done"
        elif earned > 0 or failures < len(targets):
            rec.grading_status = "partial"
        else:
            rec.grading_status = "failed"
        _touch(rec)
        session.commit()
