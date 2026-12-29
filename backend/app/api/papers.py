from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.core.scores import round_score
from app.models import ExamRecord, Paper, PaperQuestion, PaperSection, Question, Subject
from app.models.user import User
from app.api.serialize import load_paper_payload

router = APIRouter(prefix="/api/papers", tags=["papers"])


def _rec_score(rec: ExamRecord) -> tuple[float | None, float | None]:
    """一条模考记录的 (得分, 满分) —— 与前端 score.js 的 scoreView 同口径。

    主观题没批完时只算客观分（纯主观卷则算已批的主观分），分母始终是卷面满分。

    **取整走 `app/core/scores.py:round_score`**（ROUND_HALF_UP）：
    内置 `round()` 是银行家舍入（2.55 → 2.5），与报告页/交卷判分差 0.1。
    """
    obj_s = float(rec.objective_score or 0)
    obj_t = float(rec.objective_total or 0)
    sub_s = float(rec.subjective_score or 0)
    sub_t = float(rec.subjective_total or 0)
    graded = rec.grading_status in ("done", "partial")
    if obj_t > 0 and sub_t > 0:
        if graded:
            return round_score(obj_s + sub_s), round_score(obj_t + sub_t)
        return round_score(obj_s), round_score(obj_t)
    if obj_t > 0:
        return round_score(obj_s), round_score(obj_t)
    if sub_t > 0:
        return round_score(sub_s), round_score(sub_t)
    return None, None


@router.get("")
def list_papers(
    subject: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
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

    # 每卷「实到分值」= 该卷所有题目的分值之和。判断「源卷收录不全」要看分值缺口，
    # 不能拿题数比总分：英语二 48 题就是满分 100 的完整卷（题数远小于总分），
    # 判成缺分会误报；高项综合知识 75 分制只录到 53 题才是真的缺。
    #
    # 选做题池卷（高项案例/论文：候选题全挂在卷上，实考只选 K 道）不能用候选和
    # 判缺口 —— 候选和必然大于卷面满分。口径改为：选做分区按「选 K 道 × 单道分」
    # 折算成生效分值再比。
    paper_ids = [p.id for p, _, _ in rows]
    sec_score_sum: dict[int, float] = {}
    sec_of_paper: dict[int, list[int]] = {}
    if paper_ids:
        for pid, sid, sm in session.execute(
            select(PaperSection.paper_id, PaperSection.id, func.coalesce(func.sum(Question.score), 0))
            .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
            .join(Question, Question.id == PaperQuestion.question_id)
            .where(PaperSection.paper_id.in_(paper_ids))
            .group_by(PaperSection.paper_id, PaperSection.id)
        ).all():
            sec_score_sum[sid] = float(sm or 0)
            sec_of_paper.setdefault(pid, []).append(sid)

    # 选做题池（高项案例/论文）：卷里挂的是全部候选题，卷卡要显示「候选 N 道（选 K 道）」
    from app.core.paper_choice import paper_units_bulk

    unit_counts: dict[int, tuple[int, int | None, str]] = {}
    # 分区 → (候选单元列表, 选几个)；选做分区的生效分值 = 选几个 × 单道满分
    pool: dict[int, tuple[list[dict], int]] = {}
    # **只对有选做分区的卷算候选单元** —— 行测 736 卷/申论 934 卷**一张都没有**
    # 选做分区，逐卷算候选单元纯属白干（每卷 3 次 SQL，实测把列表页拖到 7.7 秒）。
    if paper_ids:
        pool_papers = [
            pid
            for pid in session.scalars(
                select(PaperSection.paper_id)
                .where(
                    PaperSection.paper_id.in_(paper_ids),
                    PaperSection.choose_count.isnot(None),
                )
                .distinct()
            ).all()
        ]
        # 批量取：736×3 次查询 → 2 次
        try:
            by_paper = paper_units_bulk(session, pool_papers)
        except Exception:  # noqa: BLE001 元数据异常不该让列表整页 500
            by_paper = {}
        for pid in pool_papers:
            for sec_id, units in (by_paper.get(pid) or {}).items():
                if not units:
                    continue
                sec = session.get(PaperSection, sec_id)
                if sec is None:
                    continue
                if sec.choose_count:
                    unit_counts[pid] = (len(units), sec.choose_count, sec.name)
                    pool[sec_id] = (units, sec.choose_count)

    def effective_score(pid: int) -> float:
        """卷的生效分值（选做分区按折算后的 K 道算）。"""
        total = 0.0
        for sid in sec_of_paper.get(pid, []):
            if sid in pool:
                units, choose = pool[sid]
                best = max((float(u.get("score") or 0) for u in units), default=0.0)
                total += best * choose
            else:
                total += sec_score_sum.get(sid, 0.0)
        return round_score(total)

    # 每卷的**用户状态**：进行中（断点续答）/ 已考最高分 / 考过次数
    # 卷卡上直接标出来，用户不用点进去才知道自己考没考过、要不要接着做。
    in_progress: dict[int, bool] = {}
    best: dict[int, tuple[float | None, float | None]] = {}
    attempts: dict[int, int] = {}
    if paper_ids:
        recs = session.scalars(
            select(ExamRecord).where(
                ExamRecord.user_id == user.id,
                ExamRecord.paper_id.in_(paper_ids),
            )
        ).all()
        for rec in recs:
            attempts[rec.paper_id] = attempts.get(rec.paper_id, 0) + 1
            if rec.status == "in_progress":
                in_progress[rec.paper_id] = True
                continue
            s, t = _rec_score(rec)
            if s is None:
                continue
            prev = best.get(rec.paper_id)
            if prev is None or s > (prev[0] or 0):
                best[rec.paper_id] = (s, t)

    out = []
    for p, _, qn in rows:
        total = float(p.total_score) if p.total_score else None
        got = effective_score(p.id)
        # 实到分值明显低于卷面总分 → 源卷没收齐（留 5% 容差，避开分值口径小差）
        incomplete = bool(total and got and got < total * 0.95)
        item = {
            "id": p.id,
            "year": p.year,
            "name": p.name,
            "total_score": total,
            "duration_minutes": p.duration_minutes,
            "question_count": qn,
            "score_got": round_score(got),
            "incomplete": incomplete,
        }
        if p.id in unit_counts:
            n_units, choose, block_name = unit_counts[p.id]
            item["choice"] = {
                "units": n_units,
                "choose": choose,
                "block": block_name,
            }
        if in_progress.get(p.id):
            item["in_progress"] = True
        if p.id in best:
            s, t = best[p.id]
            item["best_score"] = s
            item["best_total"] = t
        if attempts.get(p.id):
            item["attempts"] = attempts[p.id]
        out.append(item)
    return out


@router.get("/{paper_id}")
def paper_detail(paper_id: int, session: Session = Depends(get_session)):
    payload = load_paper_payload(session, paper_id, include_answers=False)
    if payload is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    return payload
