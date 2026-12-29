"""目标分析的确定性部分：把作答/错题/模考记录归成「提分地图」。

AI 只负责解释与排序，确定性的账必须自己算准：
  - 每个考点的失分（错题未消灭 × 该题满分）= 提分空间
  - 每个模块的正确率 = 短板定位
  - 历次模考估分 = 当前水平与趋势
这三块拼起来才是「距目标还差多少分、该先补哪一块」。
"""

from __future__ import annotations

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.models import (
    AnswerRecord, ExamRecord, KnowledgePoint, Module, Paper, Question, Subject, WrongItem,
)
from app.models.question import question_knowledge_point


def _subject_id(session: Session, subject_code: str) -> int | None:
    return session.scalar(select(Subject.id).where(Subject.code == subject_code))


def module_stats(session: Session, user_id: int, subject_code: str) -> list[dict]:
    """模块正确率（按模块）。"""
    rows = session.execute(
        select(
            Module.code, Module.name,
            func.count(AnswerRecord.id),
            func.sum(cast(AnswerRecord.is_correct, Integer)),
        )
        .join(Question, AnswerRecord.question_id == Question.id)
        .join(Module, Question.module_id == Module.id)
        .where(
            AnswerRecord.user_id == user_id,
            AnswerRecord.is_correct.is_not(None),
            Module.subject_id == _subject_id(session, subject_code),
        )
        .group_by(Module.code, Module.name)
    ).all()
    out = []
    for code, name, attempts, correct in rows:
        attempts = int(attempts or 0)
        correct = int(correct or 0)
        out.append({
            "code": code, "name": name, "attempts": attempts, "correct": correct,
            "accuracy": round(correct / attempts * 100) if attempts else None,
        })
    out.sort(key=lambda m: (m["accuracy"] is None, m["accuracy"] if m["accuracy"] is not None else 0))
    return out


def knowledge_point_stats(session: Session, user_id: int, subject_code: str) -> list[dict]:
    """考点维度的正确率与提分空间（未消灭错题的满分之和）。"""
    sub_id = _subject_id(session, subject_code)
    if sub_id is None:
        return []

    # 「未消灭错题的题」集合：先按 question_id 去重（同一题可能有多条错题记录）
    wrong_q = (
        select(
            WrongItem.question_id.label("question_id"),
            func.coalesce(Question.score, 0).label("score"),
        )
        .join(Question, Question.id == WrongItem.question_id)
        .where(WrongItem.user_id == user_id, WrongItem.mastered.is_(False))
        .distinct()
        .subquery()
    )

    attempted = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("attempted"),
            func.sum(cast(AnswerRecord.is_correct, Integer)).label("correct"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .where(AnswerRecord.user_id == user_id)
        # 主观题 is_correct 为 NULL（待 AI 批改）：没有对错，不进正确率的分母
        # （口径与 module_stats / overall_stats 一致，之前这里漏了 → 考点正确率被拉低）
        .where(AnswerRecord.is_correct.is_not(None))
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )
    # 未消灭错题：每题按满分计损失（这道题现在还不会 → 提分空间就是它的分值）
    #
    # **必须按题目去重**：一道题常挂 2~4 个考点，直接 `sum(score)` 会把同一道题
    # 的满分在每个考点上各算一次 → 行测实测「考点维度和 223 分」，
    # 而该科满分只有 100（真实值 113，膨胀 1.97 倍）。
    # 「可回收失分」是直接喂给 AI 与 UI 的数字，虚高会误导用户。
    #
    # 但**逐考点**的 lost_points 仍按考点归属给（考点是提分地图的单位：
    # 「这个考点还能捡回多少分」）；**科目总和**另由 `lost_points_total`
    # 按题目去重给出（见 knowledge_point_stats 末尾的 total_lost_points）。
    lost = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("wrong_open"),
            func.sum(wrong_q.c.score).label("lost_points"),
        )
        .join(
            wrong_q,
            wrong_q.c.question_id == question_knowledge_point.c.question_id,
        )
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )
    rows = session.execute(
        select(
            KnowledgePoint.name,
            func.coalesce(attempted.c.attempted, 0),
            func.coalesce(attempted.c.correct, 0),
            func.coalesce(lost.c.wrong_open, 0),
            func.coalesce(lost.c.lost_points, 0),
        )
        .join(Module, KnowledgePoint.module_id == Module.id)
        .outerjoin(attempted, attempted.c.kp_id == KnowledgePoint.id)
        .outerjoin(lost, lost.c.kp_id == KnowledgePoint.id)
        .where(Module.subject_id == sub_id)
    ).all()

    out = []
    for name, attempted_n, correct_n, wrong_open, lost_points in rows:
        attempted_n = int(attempted_n or 0)
        correct_n = int(correct_n or 0)
        wrong_open = int(wrong_open or 0)
        lost_points = float(lost_points or 0)
        if attempted_n == 0 and wrong_open == 0:
            continue  # 没碰过的考点不进地图（噪音）
        out.append({
            "name": name,
            "attempted": attempted_n,
            "correct": correct_n,
            "accuracy": round(correct_n / attempted_n * 100) if attempted_n else None,
            "wrong_open": wrong_open,
            "lost_points": round(lost_points, 1),
        })
    # 提分空间降序（错得越多、丢分越多 → 越该先补）
    out.sort(key=lambda k: (-k["lost_points"], k["accuracy"] if k["accuracy"] is not None else 101))
    return out


def lost_points_total(session: Session, user_id: int, subject_code: str) -> float:
    """科目级「可回收失分」总量（**按题目去重**）。

    逐考点的 lost_points 相加会重复计入（一题挂多个考点）→ 行测实测
    223 分 vs 真实 113 分（该科满分只有 100）。这个数字直接展示给用户、
    也喂给 AI，必须是去重后的真值。
    """
    sub_id = _subject_id(session, subject_code)
    if sub_id is None:
        return 0.0
    wq = (
        select(
            WrongItem.question_id.label("question_id"),
            func.coalesce(Question.score, 0).label("score"),
        )
        .join(Question, Question.id == WrongItem.question_id)
        .join(Module, Question.module_id == Module.id)
        .where(
            WrongItem.user_id == user_id,
            WrongItem.mastered.is_(False),
            Module.subject_id == sub_id,
        )
        .distinct()
        .subquery()
    )
    total = session.scalar(
        select(func.coalesce(func.sum(wq.c.score), 0)).select_from(wq)
    )
    return float(total or 0)


def exam_scores(session: Session, user_id: int, subject_code: str) -> list[dict]:
    """历次模考估分（客观 + 已批改主观）。"""
    recs = session.execute(
        select(ExamRecord, Paper.year)
        .join(Paper, ExamRecord.paper_id == Paper.id)
        .where(
            ExamRecord.user_id == user_id,
            ExamRecord.status == "submitted",
            Paper.subject_id == _subject_id(session, subject_code),
        )
        .order_by(ExamRecord.submitted_at)
    ).all()
    from app.core.grading_objective import is_objective
    from app.core.scores import round_score, sum_scores

    out = []
    for rec, year in recs:
        rows = session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
        obj_parts: list[float] = []
        sub_parts: list[float] = []
        for r in rows:
            q = r.question
            if q is None:
                continue
            score = float(r.score or 0)
            if is_objective(q.qtype):
                obj_parts.append(score)
            else:
                sub_parts.append(score)
        obj = sum_scores(obj_parts)
        sub = sum_scores(sub_parts)
        out.append({
            "exam_id": rec.id, "year": year,
            "objective": obj, "subjective": sub,
            "estimate": round_score(obj + sub),
            "date": rec.submitted_at.strftime("%m-%d") if rec.submitted_at else None,
        })
    return out


def overall_stats(session: Session, user_id: int, subject_code: str) -> dict:
    """整体正确率与已做题量。"""
    row = session.execute(
        select(
            func.count(AnswerRecord.id),
            func.sum(cast(AnswerRecord.is_correct, Integer)),
        )
        .join(Question, AnswerRecord.question_id == Question.id)
        .join(Module, Question.module_id == Module.id)
        .where(
            AnswerRecord.user_id == user_id,
            AnswerRecord.is_correct.is_not(None),
            Module.subject_id == _subject_id(session, subject_code),
        )
    ).one()
    attempted = int(row[0] or 0)
    correct = int(row[1] or 0)
    wrong_open = session.scalar(
        select(func.count(WrongItem.id))
        .join(Question, WrongItem.question_id == Question.id)
        .join(Module, Question.module_id == Module.id)
        .where(
            WrongItem.user_id == user_id,
            WrongItem.mastered.is_(False),
            Module.subject_id == _subject_id(session, subject_code),
        )
    ) or 0
    return {
        "attempted": attempted,
        "correct": correct,
        "accuracy": round(correct / attempted * 100) if attempted else None,
        "wrong_open": int(wrong_open),
    }
