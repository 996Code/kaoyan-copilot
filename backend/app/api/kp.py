"""考点掌握度：按考点的答题正确率与未消灭错题数（AI 卷题目带考点标注）。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.orm import Session

from app.core.auth import current_user
from app.core.db import get_session
from app.models import AnswerRecord, KnowledgePoint, Module, Question, Subject, WrongItem
from app.models.question import question_knowledge_point
from app.models.user import User

router = APIRouter(prefix="/api/kp", tags=["kp"])

# 单页最多取多少条：公考行测有 12057 个考点，一次全量会把响应撑到 1.8MB、
# 前端一次渲染 80000+ 个 DOM 节点（页面高 880 米）—— 必须分页。
PAGE_MAX = 200


@router.get("/stats")
def stats(
    subject: str,
    mode: str = "active",
    module: str | None = None,
    q: str | None = None,
    limit: int = 30,
    offset: int = 0,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    """按考点统计：答题数/答对数/正确率/未消灭错题数，正确率升序（薄弱在前）。

    参数：
      mode    active=只含有作答或有未消灭错题的（默认，学生只关心自己练过的）；
              all=全部考点（含未作答的）
      module  按模块过滤（行测 7 个模块，能把 12057 个考点拆开看）
      q       考点名模糊搜索
      limit/offset 分页（limit 上限 PAGE_MAX）

    返回 { items, total, active_total, all_total, modules }：
      total       当前条件下匹配的总条数
      active_total  含有作答/错题的条数
      all_total     全部条数
      modules     该科目下有考点的模块及考点数（前端做模块切换）
    """
    kp_cols = (
        select(
            KnowledgePoint.id.label("kp_id"),
            KnowledgePoint.name.label("name"),
            KnowledgePoint.description.label("desc"),
            Module.code.label("module_code"),
            Module.name.label("module_name"),
        )
        .join(Module, KnowledgePoint.module_id == Module.id)
        .join(Subject, Module.subject_id == Subject.id)
        .where(Subject.code == subject)
        .subquery()
    )

    answered = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("attempted"),
            func.sum(cast(AnswerRecord.is_correct, Integer)).label("correct"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(AnswerRecord, AnswerRecord.question_id == Question.id)
        .where(AnswerRecord.user_id == user.id)
        # 主观题 is_correct 为 NULL（待 AI 批改）：它没有对错，不该进正确率的分母，
        # 否则「未批改的主观题」会被算成答错，正确率被拉低（库里 essay 占 8%）。
        .where(AnswerRecord.is_correct.isnot(None))
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )

    wrong_open = (
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            func.count().label("wrong_open"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .join(WrongItem, WrongItem.question_id == Question.id)
        .where(WrongItem.user_id == user.id, WrongItem.mastered.is_(False))
        # 一题常挂 2~4 个考点，不去重的话同一道错题会在每个考点各数一次 →
        # 「待巩固错题」总数与真实题数对不上（实测行测 223 vs 133）。
        .group_by(question_knowledge_point.c.knowledge_point_id)
        .subquery()
    )

    # 题目级去重集合（用于「待巩固错题」总数）：
    # 同一道题挂多个考点 → 在汇总口径里只算一次。
    wrong_questions = (
        select(WrongItem.question_id.label("question_id"))
        .where(WrongItem.user_id == user.id, WrongItem.mastered.is_(False))
        .distinct()
        .subquery()
    )

    # 合法性交给 subjects 表（新考试域 gaoxiang 等自动放行），白名单不再硬编码
    legal = session.scalar(select(Subject.id).where(Subject.code == subject))
    if legal is None:
        raise HTTPException(status_code=400, detail="科目不合法")

    # 「有数据」口径：有作答，或有未消灭错题 —— 学生只关心练过 / 错了的考点
    has_data = or_(
        func.coalesce(answered.c.attempted, 0) > 0,
        func.coalesce(wrong_open.c.wrong_open, 0) > 0,
    )

    base = (
        select(
            kp_cols.c.name,
            kp_cols.c.module_code,
            kp_cols.c.module_name,
            func.coalesce(answered.c.attempted, 0),
            func.coalesce(answered.c.correct, 0),
            func.coalesce(wrong_open.c.wrong_open, 0),
            kp_cols.c.desc,
        )
        .select_from(kp_cols)
        .outerjoin(answered, answered.c.kp_id == kp_cols.c.kp_id)
        .outerjoin(wrong_open, wrong_open.c.kp_id == kp_cols.c.kp_id)
    )

    # 计数：all_total = 当前筛选范围内全部考点；active_total = 其中有数据的。
    # 另有「科目级」计数：不受模块/搜索影响 —— 前端的「练过的 N / 全部 M」开关与
    # 「全部模块（N）」下拉要用它，否则一切换模块开关上的数字就跟着变，用户会以为
    # 「练过的」被清空了。
    scope = select(func.count()).select_from(kp_cols)
    if module:
        scope = scope.where(kp_cols.c.module_code == module)
    if q:
        scope = scope.where(kp_cols.c.name.ilike(f"%{q}%"))
    all_total = int(session.scalar(scope) or 0)

    count_active = (
        select(func.count())
        .select_from(kp_cols)
        .outerjoin(answered, answered.c.kp_id == kp_cols.c.kp_id)
        .outerjoin(wrong_open, wrong_open.c.kp_id == kp_cols.c.kp_id)
        .where(has_data)
    )
    if module:
        count_active = count_active.where(kp_cols.c.module_code == module)
    if q:
        count_active = count_active.where(kp_cols.c.name.ilike(f"%{q}%"))
    active_total = int(session.scalar(count_active) or 0)

    # 科目级计数（不带模块/搜索过滤）
    subject_all_total = int(
        session.scalar(select(func.count()).select_from(kp_cols)) or 0
    )
    subject_active_total = int(
        session.scalar(
            select(func.count())
            .select_from(kp_cols)
            .outerjoin(answered, answered.c.kp_id == kp_cols.c.kp_id)
            .outerjoin(wrong_open, wrong_open.c.kp_id == kp_cols.c.kp_id)
            .where(has_data)
        )
        or 0
    )

    # 汇总口径（必须按整个范围算，不能按当前页算 —— 分页后页面只显示前 30 条，
    # 用页内数据算「总正确率」会得出一个错误的数）
    #
    # 「待巩固错题」总数按**题目去重**（一题挂多考点时只算一次）；
    # 「总答题数 / 总答对数」按考点维度汇总（与逐考点展示口径一致）。
    agg = (
        select(
            func.coalesce(func.sum(answered.c.attempted), 0),
            func.coalesce(func.sum(answered.c.correct), 0),
        )
        .select_from(kp_cols)
        .outerjoin(answered, answered.c.kp_id == kp_cols.c.kp_id)
        .outerjoin(wrong_open, wrong_open.c.kp_id == kp_cols.c.kp_id)
        .where(has_data)
    )
    if module:
        agg = agg.where(kp_cols.c.module_code == module)
    if q:
        agg = agg.where(kp_cols.c.name.ilike(f"%{q}%"))
    agg_row = session.execute(agg).one()
    active_attempted = int(agg_row[0] or 0)
    active_correct = int(agg_row[1] or 0)

    # 去重后的待巩固题数：限当前科目 / 模块 / 搜索范围
    wrong_q_scope = (
        select(wrong_questions.c.question_id)
        .join(Question, Question.id == wrong_questions.c.question_id)
        .join(Module, Question.module_id == Module.id)
        .where(Module.subject_id == legal)
    )
    if module:
        wrong_q_scope = wrong_q_scope.where(Module.code == module)
    if q:
        wrong_q_scope = wrong_q_scope.where(
            Question.id.in_(
                select(question_knowledge_point.c.question_id)
                .join(KnowledgePoint, KnowledgePoint.id == question_knowledge_point.c.knowledge_point_id)
                .where(KnowledgePoint.name.ilike(f"%{q}%"))
            )
        )
    active_wrong_open = int(session.scalar(
        select(func.count()).select_from(wrong_q_scope.subquery())
    ) or 0)

    # 查当前页
    page = base
    if module:
        page = page.where(kp_cols.c.module_code == module)
    if q:
        page = page.where(kp_cols.c.name.ilike(f"%{q}%"))
    if mode == "active":
        page = page.where(has_data)

    page = page.order_by(
        func.coalesce(answered.c.correct, 0) * 1.0 / func.nullif(func.coalesce(answered.c.attempted, 0), 0),
        kp_cols.c.name,
    ).limit(max(1, min(limit, PAGE_MAX))).offset(max(0, offset))

    rows = session.execute(page).all()

    items = []
    for name, module_code, module_name, attempted, correct, wrong, desc in rows:
        items.append({
            "name": name,
            "module_code": module_code,
            "module_name": module_name,
            "attempted": int(attempted),
            "correct": int(correct),
            "accuracy": round(int(correct) / attempted, 3) if attempted else None,
            "wrong_open": int(wrong),
            "desc": desc,
        })

    # 该科目下有考点的模块（前端做模块切换用）
    module_rows = session.execute(
        select(
            Module.code,
            Module.name,
            func.count(KnowledgePoint.id),
        )
        .join(Subject, Module.subject_id == Subject.id)
        .outerjoin(KnowledgePoint, KnowledgePoint.module_id == Module.id)
        .where(Subject.code == subject)
        .group_by(Module.id, Module.code, Module.name)
        .having(func.count(KnowledgePoint.id) > 0)
        .order_by(func.count(KnowledgePoint.id).desc())
    ).all()

    return {
        "items": items,
        "total": active_total if mode == "active" else all_total,
        "active_total": active_total,
        "all_total": all_total,
        # 科目级计数（不受模块/搜索影响）：前端开关与「全部模块」下拉用
        "subject_active_total": subject_active_total,
        "subject_all_total": subject_all_total,
        # 汇总（按整个范围算，不是当前页）
        "attempted": active_attempted,
        "correct": active_correct,
        "accuracy": round(active_correct / active_attempted, 3) if active_attempted else None,
        "wrong_open": active_wrong_open,
        "modules": [
            {"code": c, "name": n, "count": cnt} for c, n, cnt in module_rows
        ],
    }
