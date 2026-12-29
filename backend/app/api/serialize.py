"""题目/题组/试卷的 JSON 序列化（答题视图默认不带答案）。"""

from app.core.paper_choice import clean_group_title
from app.models import Paper, PaperSection, Question, QuestionGroup


def _f(v):
    return float(v) if v is not None else None


def question_dict(q: Question, include_answer: bool = False, pos: int | None = None) -> dict:
    raw = q.raw or {}
    d = {
        "id": q.id,
        "number": q.number,
        # 卷内序号（本卷第几题，1 起）。q.number 是题目在原卷里的题号，
        # 同一题被多套卷复用（联考）时库里只存一份 → 展示必须用卷内序号，
        # 否则答题卡会显示 5,3,4,9,4… 这种乱序题号。
        "pos": pos,
        "qtype": q.qtype,
        "stem": q.stem,
        "stem_format": q.stem_format,
        "options": q.options,
        "score": _f(q.score),
        "group_id": q.group_id,
        "image_path": q.image_path,
        "has_answer": q.answer is not None,
        "disputed": bool(raw.get("answer_disputed")),
        "kps": [kp.name for kp in q.knowledge_points] if q.knowledge_points else [],
    }
    if include_answer:
        d["answer"] = q.answer
        d["analysis"] = q.analysis
        d["structured"] = q.structured_analysis
    return d


def group_dict(
    g: QuestionGroup,
    questions: list[Question],
    include_answer: bool = False,
    positions: dict[int, int] | None = None,
) -> dict:
    return {
        "id": g.id,
        "title": clean_group_title(g.title),   # 剥掉旧数据里的 `__CASE__` 内部标记
        "material": g.material,
        "material_format": g.material_format,
        "material_image": g.material_image,
        "options": g.options,
        "gtype": (g.extra or {}).get("gtype"),
        "questions": [
            question_dict(q, include_answer, (positions or {}).get(q.id))
            for q in questions
        ],
    }


def paper_dict(
    paper: Paper,
    sections: list[PaperSection],
    items: list,  # [(section_id, sort, group_id, question)]
    include_answers: bool = False,
    group_lookup: dict | None = None,
    chosen_units: dict | None = None,
) -> dict:
    """整卷 JSON。

    chosen_units: {section_id(str): [unit_key, ...]} —— 学生选中的候选单元。
      * 该分区已选 → 只下发选中单元的题目（未选的候选不占答题卡/不计入成绩）
      * 该分区未选 → 全部候选都下发（答题页要先让考生挑）
    """
    from app.core.paper_choice import build_section_units, selected_units, unit_key

    sec_order = {s.id: s.sort for s in sections}
    ordered = sorted(items, key=lambda x: (sec_order.get(x[0], 0), x[1] or 0))

    # 候选单元（选做题池）：分区 choose_count 非空时，卷里挂的是全部候选题
    units_by_section: dict[int, list[dict]] = {}
    unit_maps: dict[int, dict[int, str]] = {}
    for sec in sections:
        sec_items = [(o, g, q) for (s, o, g, q) in ordered if s == sec.id]
        units, qmap = build_section_units(sec_items, group_lookup)
        units_by_section[sec.id] = units
        unit_maps[sec.id] = qmap
    unit_index: dict[int, dict[str, dict]] = {
        sec.id: {u["key"]: u for u in units_by_section[sec.id]} for sec in sections
    }
    sec_by_id = {s.id: s for s in sections}

    def chosen_of(section_id: int) -> list[str]:
        raw = (chosen_units or {}).get(str(section_id)) or (chosen_units or {}).get(section_id) or []
        return list(raw)

    def unit_allowed(section_id: int, group_id, q) -> bool:
        """选做题池：学生已做出选择时，只保留选中的单元。"""
        sec = sec_by_id.get(section_id)
        if sec is None or not sec.choose_count:
            return True
        picked = chosen_of(section_id)
        if not picked:
            return True  # 还没选 → 全部候选先给考生挑
        key = unit_maps.get(section_id, {}).get(q.id) or unit_key(group_id, q)
        allowed = {u["key"] for u in selected_units(sec, units_by_section.get(section_id, []), picked)}
        return key in allowed

    # 先过滤出真正下发的题目，再算卷内序号（否则答题卡序号会跳号）
    visible = [
        (sid, sort, gid, q)
        for (sid, sort, gid, q) in ordered
        if unit_allowed(sid, gid, q)
    ]
    positions: dict[int, int] = {}
    for i, (_sid, _sort, _gid, q) in enumerate(visible, start=1):
        positions[q.id] = i

    by_section: dict[int, list] = {s.id: [] for s in sections}
    emitted_groups: set[int] = set()

    def resolve_group(gid: int | None):
        """按题组 id 取题组对象。

        组的归属有两种写法：paper_questions.group_id（题在卷里挂在哪个组）
        与 questions.group_id（题本身属于哪个组）。公考域的资料分析材料
        只写了前者，q.group 会是 None → 必须按 id 查表，不能只依赖 ORM 关系。
        """
        if not gid:
            return None
        if group_lookup is not None and gid in group_lookup:
            return group_lookup[gid]
        return None

    def block_unit(section_id: int, group_id, q) -> dict | None:
        idx = unit_index.get(section_id) or {}
        key = unit_maps.get(section_id, {}).get(q.id) or unit_key(group_id, q)
        u = idx.get(key)
        if u is None:
            return None
        return {"key": u["key"], "title": u["title"], "score": u["score"], "count": u["count"]}

    for section_id, _sort, group_id, q in visible:
        blocks = by_section.setdefault(section_id, [])
        gid = group_id or q.group_id
        if gid and gid not in emitted_groups:
            group = resolve_group(gid)
            if group is None:
                # 题组查不到（组被删/数据不一致）→ 退化成独立题，别让整卷 500
                blocks.append({
                    "kind": "question",
                    "question": question_dict(q, include_answers, positions.get(q.id)),
                    "unit": block_unit(section_id, gid, q),
                })
                continue
            group_qs = [iq for _s, _o, g2, iq in items if (g2 or iq.group_id) == gid]
            group_qs.sort(key=lambda x: positions.get(x.id, 0))
            blocks.append({
                "kind": "group",
                "group": group_dict(group, group_qs, include_answers, positions),
                "unit": block_unit(section_id, gid, q),
            })
            emitted_groups.add(gid)
        elif gid is None:
            blocks.append({
                "kind": "question",
                "question": question_dict(q, include_answers, positions.get(q.id)),
                "unit": block_unit(section_id, gid, q),
            })

    def unit_payload(sec: PaperSection) -> list[dict]:
        units = units_by_section.get(sec.id, [])
        if not sec.choose_count:
            return []
        picked = chosen_of(sec.id)
        picked_keys = set(picked)
        if not picked_keys:
            # 还没选：按默认选法（已作答优先，其次前 N 个）标出默认选中项
            picked_keys = {u["key"] for u in selected_units(sec, units, [])}
        return [
            {
                "key": u["key"],
                "title": u["title"],
                "preview": u.get("preview", ""),
                "score": u["score"],
                "count": u["count"],
                "selected": u["key"] in picked_keys,
            }
            for u in units
        ]

    return {
        "id": paper.id,
        "subject_code": paper.subject.code if paper.subject else None,
        "year": paper.year,
        "name": paper.name,
        "source": paper.source,
        "total_score": _f(paper.total_score),
        "duration_minutes": paper.duration_minutes,
        "sections": [
            {
                "id": s.id,
                "name": s.name,
                "sort": s.sort,
                "score_subtotal": _f(s.score_subtotal),
                "instructions": s.instructions,
                "choose_count": s.choose_count,
                "choice_note": s.choice_note,
                "units": unit_payload(s),
                "blocks": by_section.get(s.id, []),
            }
            for s in sorted(sections, key=lambda s: s.sort)
        ],
    }


def load_paper_payload(
    session, paper_id: int, include_answers: bool = False, chosen_units: dict | None = None
) -> dict | None:
    from sqlalchemy import select

    from app.models import PaperQuestion

    paper = session.get(Paper, paper_id)
    if paper is None:
        return None
    rows = session.execute(
        select(PaperSection, PaperQuestion, Question)
        .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
        .join(Question, PaperQuestion.question_id == Question.id)
        .where(PaperSection.paper_id == paper_id)
        .order_by(PaperSection.sort, PaperQuestion.sort)
    ).all()
    items = [(sec.id, pq.sort, pq.group_id, q) for sec, pq, q in rows]
    sections = session.scalars(
        select(PaperSection).where(PaperSection.paper_id == paper_id)
    ).all()
    # 题组表：paper_questions.group_id 指向的组未必能通过 q.group 取到
    # （公考资料分析材料只写了卷内挂载，没写 questions.group_id）→ 统一查表。
    group_ids = {
        gid
        for _s, _o, gid, _q in items
        if gid
    } | {q.group_id for _s, _o, _g, q in items if q.group_id}
    group_lookup: dict[int, QuestionGroup] = {}
    if group_ids:
        for g in session.scalars(
            select(QuestionGroup).where(QuestionGroup.id.in_(group_ids))
        ).all():
            group_lookup[g.id] = g
    return paper_dict(paper, list(sections), items, include_answers, group_lookup, chosen_units)
