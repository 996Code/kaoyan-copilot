"""整卷模考：开考（断点续答）、保存、交卷判分（客观即时、主观后台 AI 批改）、历史。"""

import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serialize import load_paper_payload
from app.core.auth import current_user
from app.core.auto_grade import (
    auto_grade_exam,
    grading_is_stale,
    refresh_subjective_totals,
    subjective_scope,
    subjective_targets,
)
from app.core.db import get_session
from app.core.grading_objective import grade, is_objective
from app.core.llm import llm_ready
from app.core.paper_choice import (
    answered_unit_keys,
    effective_question_ids,
    exam_units,
    paper_units,
    selected_units,
)
from app.core.scores import round_score, sum_scores
from app.core.settings_store import get_llm_config
from app.models import AnswerRecord, ExamRecord, Question, Subject
from app.models.user import User

router = APIRouter(prefix="/api/exams", tags=["exams"])

GRACE_SECONDS = 15  # 网络/提交延迟宽限


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _record_dict(rec: ExamRecord) -> dict:
    return {
        "id": rec.id,
        "paper_id": rec.paper_id,
        "status": rec.status,
        "duration_minutes": rec.duration_minutes,
        "started_at": rec.started_at,
        "deadline_at": rec.deadline_at,
        "submitted_at": rec.submitted_at,
        "overtime": rec.overtime,
        "objective_score": float(rec.objective_score) if rec.objective_score is not None else None,
        "objective_total": float(rec.objective_total) if rec.objective_total is not None else None,
        "grading_status": rec.grading_status,
        "subjective_score": float(rec.subjective_score) if rec.subjective_score is not None else None,
        "subjective_total": float(rec.subjective_total) if rec.subjective_total is not None else None,
        "chosen_units": rec.chosen_units or {},
        "server_now": _now(),
    }


def _answers_map(session: Session, exam_id: int) -> dict:
    rows = session.scalars(
        select(AnswerRecord).where(AnswerRecord.exam_id == exam_id)
    ).all()
    return {str(r.question_id): r.answer for r in rows}


def _paper_questions(session: Session, paper_id: int) -> list[Question]:
    from app.models import PaperQuestion, PaperSection

    return list(
        session.scalars(
            select(Question)
            .join(PaperQuestion, PaperQuestion.question_id == Question.id)
            .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
            .where(PaperSection.paper_id == paper_id)
        ).all()
    )


def _effective_questions(session: Session, rec: ExamRecord) -> list[Question]:
    """本次模考计入成绩的题目（选做题池只算选中的候选单元）。"""
    all_qs = _paper_questions(session, rec.paper_id)
    ids = effective_question_ids(session, rec)
    if not ids:
        return all_qs
    return [q for q in all_qs if q.id in ids]


def _paper_question_ids(session: Session, paper_id: int) -> set[int]:
    """本卷的全部题目 id（白名单）。

    模考作答接口的 question_id 必须落在本卷内 —— 否则用户能拿任意考试域的题
    挂到自己的模考记录上，改写那些题的考点掌握度/正确率（跨域串写）。
    """
    from app.models import PaperQuestion, PaperSection

    return set(
        session.scalars(
            select(PaperQuestion.question_id)
            .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
            .where(PaperSection.paper_id == paper_id)
        ).all()
    )


def _is_answered(your) -> bool:
    """这次作答算不算「答了」。

    多选题的作答是**数组**（["A","C"]）→ 空数组 [] 既不是 None 也不是 ""，
    用字符串判空会把「一个都没选」当成作答 → 空选被记成错题 + 打进 FSRS。
    """
    if your is None:
        return False
    if isinstance(your, (list, tuple, set)):
        return len(your) > 0
    return str(your).strip() != ""


def _save_answers(session: Session, rec: ExamRecord, answers: dict) -> None:
    """保存作答。**只接受属于本卷的题目**（跨域写脏数据的闸门）。"""
    allowed = _paper_question_ids(session, rec.paper_id)
    existing = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    for qid_str, value in answers.items():
        try:
            qid = int(qid_str)
        except (TypeError, ValueError):
            continue
        if qid not in allowed:
            continue  # 不属于本卷的题 → 丢弃
        row = existing.get(qid)
        if row is None:
            row = AnswerRecord(
                user_id=rec.user_id, exam_id=rec.id, question_id=qid, answer=value, source="exam"
            )
            session.add(row)
            existing[qid] = row
        else:
            row.answer = value


def _save_chosen_units(session: Session, rec: ExamRecord, chosen: dict) -> None:
    """保存选做题池的选择，并清掉被取消选择的候选单元上的旧作答。

    选择必须落在本卷的选做分区上，数量不超过该分区的 choose_count。
    """
    from app.models import PaperQuestion, PaperSection

    sections = {
        s.id: s
        for s in session.scalars(
            select(PaperSection).where(PaperSection.paper_id == rec.paper_id)
        ).all()
    }
    units_by_section = paper_units(session, rec.paper_id)
    clean: dict[str, list[str]] = {}
    for sec_key, keys in (chosen or {}).items():
        try:
            sec_id = int(sec_key)
        except (TypeError, ValueError):
            continue
        sec = sections.get(sec_id)
        if sec is None or not sec.choose_count:
            continue
        valid = {u["key"] for u in units_by_section.get(sec_id, [])}
        picked = [str(k) for k in (keys or []) if str(k) in valid][: sec.choose_count]
        if picked:
            clean[str(sec_id)] = picked
    rec.chosen_units = clean or None

    # 取消选择的单元 → 其题目上的作答作废（否则会算进成绩）
    dropped: set[int] = set()
    for sec_id, sec in sections.items():
        if not sec.choose_count:
            continue
        picked = set(clean.get(str(sec_id), []))
        if not picked:
            continue
        for u in units_by_section.get(sec_id, []):
            if u["key"] in picked:
                continue
            dropped.update(u["question_ids"])
    if dropped:
        # autoflush 是关的：前面刚插入的作答在这次查询里**看不见** →
        # 必须先 flush 再删，否则被取消单元的作答删不掉（残留行会污染
        # 考点掌握度/正确率统计，答题卡里还会多出一道不该出现的答案）。
        session.flush()
        for row in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all():
            if row.question_id in dropped:
                session.delete(row)


def _payload(session: Session, rec: ExamRecord, include_answers: bool, results: dict | None = None):
    paper = load_paper_payload(
        session, rec.paper_id, include_answers=include_answers, chosen_units=rec.chosen_units or {}
    )
    return {"exam": _record_dict(rec), "paper": paper, "answers": _answers_map(session, rec.id), "results": results}


class StartIn(BaseModel):
    paper_id: int


class AnswersIn(BaseModel):
    answers: dict
    # 选做题池的选择：{"<section_id>": ["g:1080", ...]}（可选，缺省沿用已存的）
    chosen_units: dict | None = None


@router.post("")
def start_exam(body: StartIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """开考；若该卷已有进行中的考试则返回原记录（断点续答）。"""
    rec = session.scalar(
        select(ExamRecord).where(
            ExamRecord.user_id == user.id,
            ExamRecord.paper_id == body.paper_id,
            ExamRecord.status == "in_progress",
        )
    )
    if rec is None:
        from app.models import Paper

        paper = session.get(Paper, body.paper_id)
        if paper is None:
            raise HTTPException(status_code=404, detail="试卷不存在")
        rec = ExamRecord(
            user_id=user.id,
            paper_id=paper.id,
            duration_minutes=paper.duration_minutes,
            deadline_at=_now() + timedelta(minutes=paper.duration_minutes),
        )
        session.add(rec)
        session.commit()
    session.refresh(rec)
    return _payload(session, rec, include_answers=False)


@router.get("/history")
def history(
    paper_id: int | None = None,
    track: str | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    from app.models import Paper, Subject

    q = (
        select(ExamRecord)
        .where(ExamRecord.user_id == user.id, ExamRecord.status == "submitted")
        .order_by(ExamRecord.submitted_at.desc())
    )
    if paper_id:
        q = q.where(ExamRecord.paper_id == paper_id)
    # **域过滤必须下推到 SQL**：原来先 limit(50) 再按域过滤 → 别的域的记录
    # 先占满 50 条窗口，当前域的记录被挤掉（库里 4 个域混在一起时尤其明显）。
    if track:
        q = q.join(Paper, Paper.id == ExamRecord.paper_id).join(
            Subject, Subject.id == Paper.subject_id
        ).where(Subject.track == track)
    recs = session.scalars(q.limit(50)).all()
    papers = {
        p.id: p
        for p in session.scalars(
            select(Paper).where(Paper.id.in_({r.paper_id for r in recs}))
        ).all()
    }
    out = []
    for r in recs:
        d = _record_dict(r)
        p = papers.get(r.paper_id)
        if p is not None:
            d["paper_name"] = p.name
            d["paper_year"] = p.year
            d["paper_source"] = p.source
            d["subject_code"] = p.subject.code if p.subject else None
        out.append(d)
    return out


def _build_results(session: Session, rec: ExamRecord) -> dict:
    """从已保存的作答记录重建逐题判分结果（报告页刷新/回看用）。"""
    questions = _effective_questions(session, rec)
    rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    results = {}
    for q in questions:
        row = rows.get(q.id)
        results[str(q.id)] = {
            "your_answer": row.answer if row else None,
            "is_correct": row.is_correct if row else None,
            "score_earned": float(row.score) if row is not None and row.score is not None else None,
            "score_total": float(q.score) if q.score is not None else None,
        }
    return results


@router.get("/{exam_id}")
def get_exam(exam_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    rec = session.get(ExamRecord, exam_id)
    if rec is None or rec.user_id != user.id:
        raise HTTPException(status_code=404, detail="考试不存在")
    include = rec.status == "submitted"
    results = _build_results(session, rec) if include else None
    return _payload(session, rec, include_answers=include, results=results)


@router.put("/{exam_id}/answers")
def save_answers(
    exam_id: int, body: AnswersIn, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    rec = session.get(ExamRecord, exam_id)
    if rec is None or rec.user_id != user.id or rec.status != "in_progress":
        raise HTTPException(status_code=409, detail="考试不存在或已交卷")
    _save_answers(session, rec, body.answers)
    if body.chosen_units is not None:
        _save_chosen_units(session, rec, body.chosen_units)
    session.commit()
    return {"saved": len(body.answers), "server_now": _now()}


@router.post("/{exam_id}/submit")
async def submit(exam_id: int, body: AnswersIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    rec = session.get(ExamRecord, exam_id)
    if rec is None or rec.user_id != user.id or rec.status != "in_progress":
        raise HTTPException(status_code=409, detail="考试不存在或已交卷")

    # 顺序要紧：先存作答、再按选做单元清理（反过来的话，被取消单元的作答
    # 会在清理之后又被写回去 → 取消不掉的旧作答）
    _save_answers(session, rec, body.answers or {})
    if body.chosen_units is not None:
        _save_chosen_units(session, rec, body.chosen_units)
    session.flush()  # autoflush 已关闭：判分前必须显式落库，否则查询看不到刚保存的作答

    questions = _effective_questions(session, rec)
    answer_rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }

    results: dict[str, dict] = {}
    obj_earned: list[float] = []
    obj_totals: list[float] = []
    for q in questions:
        row = answer_rows.get(q.id)
        your = row.answer if row else None
        entry = {
            "your_answer": your,
            "is_correct": None,
            "score_earned": None,
            "score_total": float(q.score) if q.score is not None else None,
        }
        if is_objective(q.qtype):
            obj_totals.append(float(q.score or 0))
            res = grade(q, your)
            correct = res.is_correct
            earned = round_score(float(q.score or 0) * res.score_ratio)
            # 未作答：判 0 分但不算「错」（不进错题本、不建 FSRS 卡）
            #
            # **多选题的作答是数组**：空数组 [] 既不是 None 也不是 ''，
            # 用 `str(your).strip() != ""` 判会把「一个都没选」当成作答 →
            # 空选被记成错题 + 打进 FSRS（学生明明什么都没选）。
            if _is_answered(your):
                from app.core.srs import apply_question_answer

                apply_question_answer(session, user.id, q.id, bool(correct), source="exam")
                if correct is False:
                    from app.api.wrongbook import record_wrong

                    record_wrong(session, user.id, q.id)
            obj_earned.append(earned)
            entry["is_correct"] = correct
            entry["score_earned"] = earned
            entry["correct_answer"] = res.correct_answer
            entry["detail"] = res.detail
            entry["partial"] = res.partial
            if row:
                row.is_correct = correct
                row.score = earned
        results[str(q.id)] = entry

    now = _now()
    deadline = rec.deadline_at if rec.deadline_at.tzinfo else rec.deadline_at.replace(tzinfo=timezone.utc)
    rec.overtime = now > deadline + timedelta(seconds=GRACE_SECONDS)
    rec.status = "submitted"
    rec.submitted_at = now
    rec.objective_score = sum_scores(obj_earned)
    rec.objective_total = sum_scores(obj_totals)
    # 分母口径：主观题满分 = 本卷所有可批改主观题的分值之和（= 卷面 75）
    # **交卷就写上**，不等 AI 批完：报告页/模考记录在「批改中」时也要显示「0 / 75」，
    # 否则纯主观卷（高项案例/论文）批改期间头部显示「— / —」，用户以为没有成绩。
    # （批改结束后 auto_grade_exam 会用真实得分再写回一次）
    refresh_subjective_totals(session, rec)
    # 有已作答的主观题：交卷即挂后台 AI 批改（报告页轮询状态）
    has_subjective = bool(subjective_targets(session, rec))
    if has_subjective:
        rec.grading_status = "pending"
    session.commit()
    session.refresh(rec)
    if has_subjective:
        asyncio.create_task(auto_grade_exam(rec.id))

    return _payload(session, rec, include_answers=True, results=results)


@router.get("/{exam_id}/grading")
async def grading_status(exam_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """报告页轮询批改进度（轻量：只回考试批改字段）。"""
    rec = session.get(ExamRecord, exam_id)
    if rec is None or rec.user_id != user.id:
        raise HTTPException(status_code=404, detail="考试不存在")
    d = _record_dict(rec)
    d.pop("server_now", None)
    d["has_subjective"] = bool(subjective_targets(session, rec))
    # 批改进度细分：报告页显示「已批 N / M 题」，让用户知道还剩几题没判
    scope = subjective_scope(session, rec)
    targets = subjective_targets(session, rec)
    rows = {
        r.question_id: r
        for r in session.scalars(
            select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
        ).all()
    }
    graded_n = sum(1 for q, _ in targets if rows.get(q.id) and rows[q.id].score is not None)
    d["graded_count"] = graded_n
    d["subjective_count"] = len(scope)
    d["answered_count"] = len(targets)
    # 卡死自愈：pending/grading 超过阈值无更新（服务重启等）→ 重新拉起（缓存幂等）
    if rec.grading_status in ("pending", "grading") and grading_is_stale(rec):
        asyncio.create_task(auto_grade_exam(rec.id))
    return d


@router.post("/{exam_id}/regrade")
async def regrade_exam(exam_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    """重新批改本卷全部主观题（报告页「AI 批改全部主观题」入口）。

    已批过的题走 ai_cache 直接命中（不重复烧 LLM），未批的题补判。
    题目/答案变了则缓存指纹不同 → 自动重判，不会拿到旧分数。
    """
    rec = session.get(ExamRecord, exam_id)
    if rec is None or rec.user_id != user.id:
        raise HTTPException(status_code=404, detail="考试不存在")
    if rec.status != "submitted":
        raise HTTPException(status_code=409, detail="考试尚未交卷")

    targets = subjective_targets(session, rec)
    if not targets:
        raise HTTPException(status_code=400, detail="本卷没有可批改的主观题")

    cfg = get_llm_config(session)
    if not llm_ready(cfg):
        raise HTTPException(status_code=503, detail="LLM 未配置：请管理员在「系统管理 → LLM 配置」中填写并保存")

    # 已在批改中 → 不重复拉起（避免两个批改任务同时写同一题）
    if rec.grading_status == "grading":
        return {"started": True, "already_running": True}

    rec.grading_status = "pending"
    session.commit()
    asyncio.create_task(auto_grade_exam(rec.id, force=True))
    return {"started": True, "already_running": False, "answered_count": len(targets)}
