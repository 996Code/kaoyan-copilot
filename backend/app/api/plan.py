"""40 天计划引擎：全部动态计算（FSRS 到期量 + 薄弱模块 + 词汇进度 + 模考建议）。

不做固定课表——每天打开看板时按最新学习状态实时生成今日任务，
这正是"根据学习情况灵活调整"的实现方式。
"""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.auth import current_user
from app.core.db import get_session
from app.core.grading_objective import is_objective
from app.core.scores import round_score
from app.core.tracks import exam_date_for, get_track, subject_goal
from app.models import (
    AnswerRecord, ExamRecord, Module, Paper, Question, ReviewCard, Subject, Word,
)
from app.models.user import User

router = APIRouter(prefix="/api/plan", tags=["plan"])

# 目标分/满分统一来自考试域配置中心（app/core/tracks.py），新增考试域只改那里
def _goals_for(code: str, user_id: int | None = None, session=None, track: str | None = None) -> tuple[float, float]:
    """(目标分, 满分)。用户自定义过目标 → 用用户的；否则用域配置的默认目标。

    **必须带 track**：study_goals 的唯一键是 (user_id, track, subject_code)，
    不带 track 查询会跨考试域撞到别的域留下的目标行。
    """
    if session is not None and user_id is not None:
        from app.models import StudyGoal

        stmt = select(StudyGoal).where(
            StudyGoal.user_id == user_id, StudyGoal.subject_code == code
        )
        if track:
            stmt = stmt.where(StudyGoal.track == track)
        row = session.scalar(stmt)
        if row is not None:
            goal, full = subject_goal(code)
            return float(row.target_score), (full or 100.0)
    return subject_goal(code)


def _track_subject_codes(session, track: str | None = None) -> list[str]:
    """科目 code 列表；传 track 只取该考试域（today/trends 按当前类别出数）。"""
    stmt = select(Subject.code).order_by(Subject.id)
    if track:
        stmt = stmt.where(Subject.track == track)
    return list(session.scalars(stmt).all())


def _estimate_scores(session, user_id: int) -> dict[str, list[dict]]:
    """按科目汇总每次已交卷模考的估分（客观 + 主观 AI 批改，未批主观按历史主观率估）。"""
    from app.models import AnswerRecord

    recs = session.execute(
        select(ExamRecord, Subject.code, Paper.year)
        .join(Paper, ExamRecord.paper_id == Paper.id)
        .join(Subject, Paper.subject_id == Subject.id)
        .where(ExamRecord.user_id == user_id, ExamRecord.status == "submitted")
        .order_by(ExamRecord.submitted_at)
    ).all()
    by_sub: dict[str, list[dict]] = {}
    for rec, sub_code, year in recs:
        rows = session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
        obj = sub_graded = sub_full = 0.0
        for r in rows:
            q = r.question
            if q is None:
                continue
            score = float(r.score or 0)
            if is_objective(q.qtype):
                obj += score
            else:
                sub_graded += score if r.score is not None else 0.0
                sub_full += float(q.score or 0)
                # AI 批改过（is_correct 为 None 且 score 有值）的按已批算
        est = obj + sub_graded
        by_sub.setdefault(sub_code, []).append({
            "exam_id": rec.id, "year": year,
            "objective": round_score(obj), "subjective": round_score(sub_graded),
            "estimate": round_score(est),
            "date": rec.submitted_at.strftime("%m-%d") if rec.submitted_at else None,
        })
    return by_sub


def _forecast(series: list[float], days_left: int, goal: float, full: float):
    """线性趋势外推 + 正态达标概率（实现已挪到 app/core/forecast.py，供目标分析共用）。"""
    from app.core.forecast import forecast

    return forecast(series, days_left, goal, full)


def _local_midnight_utc() -> datetime:
    now_local = datetime.now().astimezone()
    midnight_local = datetime.combine(now_local.date(), time.min, tzinfo=now_local.tzinfo)
    return midnight_local.astimezone(timezone.utc)


def _exam_date(track: str | None) -> date | None:
    """该域的考试日（按域配置取，别用全局的考研日期）。

    没有登记考试日的域 → 返回 None（倒计时/日历相关的地方要能显示「未配置」，
    而不是默默显示别的域的日期）。
    """
    iso = exam_date_for(track)
    if not iso:
        return None
    try:
        return date.fromisoformat(iso)
    except ValueError:
        return None


@router.get("/today")
def today(
    track: str | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    now = datetime.now(timezone.utc)
    exam_date = _exam_date(track)
    days_left = (exam_date - datetime.now().astimezone().date()).days if exam_date else None

    # --- 复习到期（错题卡按当前考试域过滤；单词卡只在开启背单词的域有效） ---
    due = {"wrong_question": 0, "word": 0}
    from app.api.review import _wrong_track_filter

    wrong_filter = _wrong_track_filter(session, track)
    # 单词卡属考研域专属：按 track 配置的 vocab 开关判定，不再硬编码域名
    vocab_on = get_track(track).has("vocab")
    for ct in due:
        cstmt = select(ReviewCard.id).where(
            ReviewCard.user_id == user.id, ReviewCard.card_type == ct, ReviewCard.due <= now
        )
        if ct == "wrong_question" and wrong_filter is not None:
            cstmt = cstmt.where(ReviewCard.ref_id.in_(wrong_filter))
        if ct == "word" and not vocab_on:
            due[ct] = 0
        else:
            due[ct] = len(session.scalars(cstmt).all())
    total_cards = len(
        session.scalars(select(ReviewCard.id).where(ReviewCard.user_id == user.id)).all()
    )

    # --- 词汇进度 ---
    midnight = _local_midnight_utc()
    words_learned_total = len(
        session.scalars(select(ReviewCard.id).where(ReviewCard.user_id == user.id, ReviewCard.card_type == "word")).all()
    )
    words_learned_today = len(
        session.scalars(
            select(ReviewCard.id).where(
                ReviewCard.user_id == user.id, ReviewCard.card_type == "word", ReviewCard.created_at >= midnight
            )
        ).all()
    )
    words_total = len(session.scalars(select(Word.id)).all())

    # --- 薄弱模块（正确率最低优先） ---
    rows = session.execute(
        select(
            Module.code, Module.name, Subject.code, Subject.name,
            func.count(AnswerRecord.id),
            func.sum(func.cast(AnswerRecord.is_correct, __import__("sqlalchemy").Integer)),
        )
        .join(Question, AnswerRecord.question_id == Question.id)
        .join(Module, Question.module_id == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
        .where(
            AnswerRecord.user_id == user.id,
            AnswerRecord.is_correct.is_not(None),
            Subject.track == track if track else True,
        )
        .group_by(Module.code, Module.name, Subject.code, Subject.name)
    ).all()
    modules_acc = [
        {
            "subject_code": r[2], "subject_name": r[3],
            "module_code": r[0], "module_name": r[1],
            "attempts": r[4], "correct": int(r[5] or 0),
            "accuracy": round(int(r[5] or 0) / r[4] * 100) if r[4] else None,
        }
        for r in rows
    ]
    weak_modules = sorted(
        [m for m in modules_acc if m["attempts"] >= 3 and m["accuracy"] is not None],
        key=lambda m: m["accuracy"],
    )[:3]

    # --- 模考建议：各科最新一套未考过的真题，优先推荐考得少的一科 ---
    attempted = set(
        session.scalars(
            select(ExamRecord.paper_id).where(ExamRecord.user_id == user.id, ExamRecord.status == "submitted")
        ).all()
    )
    suggestions = []
    for sub_code in _track_subject_codes(session, track):
        papers = session.execute(
            select(Paper, Subject.code, Subject.id)
            .join(Subject, Paper.subject_id == Subject.id)
            .where(Subject.code == sub_code)
            .order_by(Paper.year.desc())
        ).all()
        exam_count = (
            session.execute(
                select(func.count(ExamRecord.id))
                .join(Paper, ExamRecord.paper_id == Paper.id)
                .where(Paper.subject_id == papers[0][2], ExamRecord.user_id == user.id, ExamRecord.status == "submitted")
            ).scalar_one()
            if papers
            else 0
        )
        for p, code, _sid in papers:
            if p.id not in attempted:
                suggestions.append(
                    {
                        "paper_id": p.id, "subject_code": code, "year": p.year,
                        "name": p.name, "exam_count": exam_count,
                    }
                )
                break
    mock = (
        min(suggestions, key=lambda s: s.pop("exam_count")) if suggestions else None
    )

    # --- 近 7 天正确率 ---
    week_ago = now - timedelta(days=7)
    recent = session.scalars(
        select(AnswerRecord).where(
            AnswerRecord.user_id == user.id, AnswerRecord.is_correct.is_not(None), AnswerRecord.created_at >= week_ago
        )
    ).all()
    by_day: dict[str, list[bool]] = {}
    for r in recent:
        d = r.created_at.astimezone().strftime("%m-%d")
        by_day.setdefault(d, []).append(bool(r.is_correct))
    recent_accuracy = [
        {"date": d, "accuracy": round(sum(v) / len(v) * 100), "attempts": len(v)}
        for d, v in sorted(by_day.items())
    ]

    # --- 今日模考/练习数 ---
    exams_today = len(
        session.scalars(
            select(ExamRecord.id).where(ExamRecord.user_id == user.id, ExamRecord.created_at >= midnight)
        ).all()
    )

    return {
        "today": datetime.now().astimezone().strftime("%Y-%m-%d %A"),
        "exam_date": exam_date.isoformat() if exam_date else None,
        "days_left": days_left,
        "due": due,
        "total_cards": total_cards,
        "words": {
            "daily_target": settings.words_per_day,
            "learned_today": words_learned_today,
            "remaining_today": max(0, settings.words_per_day - words_learned_today),
            "learned_total": words_learned_total,
            "total": words_total,
        },
        "weak_modules": weak_modules,
        "modules_accuracy": modules_acc,
        "mock_suggestion": mock,
        "recent_accuracy": recent_accuracy,
        "exams_today": exams_today,
        # 学习打卡：今天有作答 + 连续天数
        "streak": _study_streak(session, user.id),
    }


def _study_streak(session, user_id: int) -> dict:
    """学习打卡：今天是否已作答 + 连续学习天数。"""
    from datetime import timedelta

    all_dates = set(
        r.strftime("%Y-%m-%d")
        for r in session.scalars(
            select(AnswerRecord.created_at).where(AnswerRecord.user_id == user_id)
        ).all()
    )
    today_str = datetime.now().astimezone().strftime("%Y-%m-%d")
    studied_today = today_str in all_dates
    # 从今天（或昨天）往前数连续天数
    streak = 0
    check = datetime.now().astimezone()
    if not studied_today:
        check -= timedelta(days=1)
    while check.strftime("%Y-%m-%d") in all_dates:
        streak += 1
        check -= timedelta(days=1)
    return {"studied_today": studied_today, "streak_days": streak}


@router.get("/calendar")
def calendar(track: str | None = None, user=Depends(current_user), session: Session = Depends(get_session)):
    """40 天冲刺日历：考试日倒排的学习阶段 + 每日完成情况。"""
    from datetime import date as DateType, timedelta

    exam_date = _exam_date(track)
    today = datetime.now().astimezone().date()
    days_left = (exam_date - today).days if exam_date else 0

    # 已学日期（有作答记录）
    studied_dates = set(
        r.strftime("%Y-%m-%d")
        for r in session.scalars(
            select(AnswerRecord.created_at).where(AnswerRecord.user_id == user.id)
        ).all()
    )
    # 已模考日期
    exam_dates = set(
        r.strftime("%Y-%m-%d")
        for r in session.scalars(
            select(ExamRecord.created_at).where(
                ExamRecord.user_id == user.id, ExamRecord.status == "submitted"
            )
        ).all()
    )

    # 学习阶段（距考试）
    phases = [
        (25, "冲刺期", "刷真题+错题重做"),
        (12, "真题模考期", "隔天一套限时模考+复盘"),
        (5, "考前调整期", "只看错题+知识卡，不做新题"),
        (0, "考试周", "背模板+调整作息"),
    ]

    days = []
    for i in range(min(42, days_left + 1)):
        d = today + timedelta(days=i)
        d_str = d.strftime("%Y-%m-%d")
        phase = next((p[1] for p in phases if days_left - i > p[0] and p[0] > 0 or (days_left - i <= p[0] and p[0] == 0)), phases[0][1])
        # 简化阶段计算
        dl = days_left - i
        if dl > 25: phase_name = "基础冲刺"
        elif dl > 12: phase_name = "真题模考"
        elif dl > 5: phase_name = "考前调整"
        else: phase_name = "考试周"
        days.append({
            "date": d_str,
            "days_to_exam": dl,
            "is_today": d == today,
            "is_past": d < today,
            "is_exam_day": dl == 0,
            "studied": d_str in studied_dates,
            "exam_taken": d_str in exam_dates,
            "phase": phase_name,
        })

    return {"exam_date": exam_date.isoformat() if exam_date else None, "days_left": days_left, "days": days}


@router.get("/trends")
def trends(
    track: str | None = None,
    user=Depends(current_user),
    session: Session = Depends(get_session),
):
    """模考成绩趋势 + 过线概率（按科目）。"""
    exam_date = _exam_date(track)
    days_left = (exam_date - datetime.now().astimezone().date()).days if exam_date else 0
    by_sub = _estimate_scores(session, user.id)
    out = {"days_left": days_left, "subjects": {}}
    for code in _track_subject_codes(session, track):
        series = by_sub.get(code) or []
        ests = [x["estimate"] for x in series]
        goal, full = _goals_for(code, user.id, session, track)
        # 排名制考试（公考）：分数线随岗位/报考比浮动，过线概率无意义 → 只给趋势
        ranking = get_track(track).ranking_based if track else False
        out["subjects"][code] = {
            "exams": series,
            "count": len(series),
            "forecast": None if ranking else _forecast(ests, days_left, goal, full),
            "goal": goal,
            "full": full,
            "ranking_based": ranking,
        }
    return out
