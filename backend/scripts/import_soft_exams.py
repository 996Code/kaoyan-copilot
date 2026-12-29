"""软考高级资格四科（系统分析师 / 系统架构设计师 / 网络规划设计师 /
系统规划与管理师）导入：ruankao 开源题库 → 本平台数据模型。

数据源（按优先级）：
  1. `data/raw/ruankao/data/{bank.json | banks/<sub>.json}`（本地全量题库）
  2. `scripts/fixtures/ruankao_<sub>.json`（随 git 走的副本，服务器部署用）

落地：
  - subjects: analyst / architect / network / planner（track='gaoxiang'）
  - modules:  章节（按 knowledge 首段或英文 slug）+ 案例分析 + 论文写作
  - knowledge_points: knowledge 全路径去重
  - papers: 每期次三块卷（综合知识 / 案例分析 / 论文）
  - questions: 单选（真题 + 模拟）、案例子题（essay）、论文（essay）

**与高项导入器的关键差异**
------------------------
1. **期次名跨科目重合** —— 「2020年下半年」五个科目都有 → 所有卷查询必须
   带 `subject_id`（走 `app/core/paper_lookup.py`）。
2. **模块划分**：上游用英文 slug + knowledge 首段，高项用中文教程章名。
   本脚本按「knowledge 首段优先、slug 兜底」建模块，模块 code 带科目前缀
   （an_/ar_/net_/pl_），因为模块 code 在全库不唯一（会计五科都用 `cj_real`）。
3. **一题多空**：软考数字题一道题里常有 2~7 个空，题库按空拆成多条 Question。
   归属判据比高项明确：
     * **规则 A**：题干里的空位编号 == 该条的 questionNo（架构师/网规师）
     * **规则 B**：题干写「请作答第 N 个空」（分析师）
   两条规则都判不出 → 保持原样（宁可不动也不改错）。
4. **案例背景残渣**：上游抓取时带进一段关键词标签行（「广播/交换机/…」），
   用 `app/core/soft_exam.clean_case_description()` 剥掉。

用法（backend 目录）：
  .venv/bin/python -I scripts/import_soft_exams.py                 # 四科全导
  .venv/bin/python -I scripts/import_soft_exams.py --only analyst  # 只导一科
  .venv/bin/python -I scripts/import_soft_exams.py --reset         # 先清该科目再重导
幂等：按 source_note='ruankao:<sub>:<原始id>' 查重，重复导入跳过。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.core.soft_exam import (  # noqa: E402
    BLOCK_CASE,
    BLOCK_CHOICE,
    BLOCK_ESSAY,
    CASE_BLOCK_TOTAL,
    CASE_CHOOSE,
    CASE_DURATION,
    CASE_UNIT_SCORE,
    ESSAY_BLOCK_TOTAL,
    ESSAY_CHOOSE,
    ESSAY_DURATION,
    ESSAY_UNIT_SCORE,
    INSTRUCTIONS,
    OBJECTIVE_DURATION,
    OBJECTIVE_TOTAL,
    SUBJECTS,
    SoftSubject,
    clean_case_description,
    distribute,
    is_placeholder_knowledge,
    knowledge_chapter,
    clean_answer,
    sanitize_text,
    slug_chapter,
    year_of,
)
from app.models import (  # noqa: E402
    KnowledgePoint, Module, Paper, PaperQuestion, PaperSection, Question,
    QuestionGroup, Subject, question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
_RAW = _ROOT / "data/raw/ruankao/data"
_FIXTURES = Path(__file__).resolve().parent / "fixtures"

TRACK = "gaoxiang"

# ---------------------------------------------------------------- 多空题规则
# 「（12）」这种带编号的空位
_BLANK_NUM = re.compile(r"[（(]\s*(\d{1,3})\s*[)）]")
# 「请作答第 2 个空」
_ASK_NTH = re.compile(r"请作答第\s*(\d+)\s*个空")
# 已被改写过的痕迹：本题要答的空是「（ ）」，其余是「（不作答）」
_NOASK = "（不作答）"
_EMPTY = "（ ）"


def _bank_path(sub: SoftSubject) -> Path:
    """题库路径：本地 data/raw 优先，回落随 git 走的 fixture。"""
    raw = _RAW / sub.bank
    if raw.exists():
        return raw
    return _FIXTURES / f"ruankao_{sub.code}.json"


def load_bank(sub: SoftSubject) -> dict:
    p = _bank_path(sub)
    if not p.exists():
        raise SystemExit(f"题库缺失：{p}（本地 data/raw 或 fixture 都没有）")
    return json.loads(p.read_text(encoding="utf-8"))


def ensure_subject(session, sub: SoftSubject) -> Subject:
    row = session.scalar(select(Subject).where(Subject.code == sub.code))
    if row is None:
        row = Subject(code=sub.code, name=sub.name, track=TRACK)
        session.add(row)
        session.flush()
    else:
        row.name = sub.name
        row.track = TRACK
    return row


def ensure_module(session, subject, code: str, name: str, sort: int) -> Module:
    mod = session.scalar(
        select(Module).where(Module.subject_id == subject.id, Module.code == code)
    )
    if mod is None:
        mod = Module(subject_id=subject.id, code=code, name=name, sort=sort)
        session.add(mod)
        session.flush()
    else:
        mod.name = name
    return mod


def find_question(session, source_note: str):
    return session.scalar(select(Question).where(Question.source_note == source_note))


def upsert_kp(session, module, name: str, sort: int) -> KnowledgePoint:
    kp = session.scalar(
        select(KnowledgePoint).where(
            KnowledgePoint.module_id == module.id, KnowledgePoint.name == name
        )
    )
    if kp is None:
        kp = KnowledgePoint(
            module_id=module.id,
            code=f"kp_{abs(hash(name)) % 10**8:08d}",
            name=name[:128],
            sort=sort,
        )
        session.add(kp)
        session.flush()
    return kp


# ---------------------------------------------------------------- 多空题归属
def resolve_blank_claim(stem: str, question_no: int | None) -> int | None:
    """这道题该答第几个空（0 起）；判不出返回 None（保持原样）。

    规则 A：题干里的空位编号 == questionNo → 就是那一个空
    规则 B：题干写「请作答第 N 个空」→ 第 N 个空（按出现顺序）
    """
    nums = [int(m) for m in _BLANK_NUM.findall(stem or "")]
    if not nums:
        return None
    # 去掉重复（同一空出现两次算一个）
    uniq: list[int] = []
    for n in nums:
        if n not in uniq:
            uniq.append(n)
    # 规则 A
    if question_no is not None and question_no in uniq:
        return uniq.index(question_no)
    # 规则 B
    m = _ASK_NTH.search(stem or "")
    if m:
        k = int(m.group(1))
        if 1 <= k <= len(uniq):
            return k - 1
    return None


def rewrite_blanks(stem: str, claimed: int) -> str:
    """本题要答的空 → 「（ ）」；其余空 → 「（不作答）」。"""
    out: list[str] = []
    last = 0
    idx = 0
    seen: set[str] = set()
    for m in _BLANK_NUM.finditer(stem or ""):
        key = m.group(1)
        # 同一编号的空只处理一次
        if key in seen:
            continue
        seen.add(key)
        out.append(stem[last:m.start()])
        out.append(_EMPTY if idx == claimed else _NOASK)
        last = m.end()
        idx += 1
    out.append(stem[last:])
    return "".join(out)


# ---------------------------------------------------------------- 导入主体
def import_subject(session, sub: SoftSubject, bank: dict, reset: bool) -> dict:
    """导入一个科目。返回统计 dict。"""
    subject = ensure_subject(session, sub)
    session.flush()

    choices = bank.get("choices") or []
    cases = bank.get("cases") or []
    essays = bank.get("essays") or []
    prefix = sub.prefix

    if reset:
        mod_ids = list(
            session.scalars(select(Module.id).where(Module.subject_id == subject.id)).all()
        )
        old_qids = (
            list(session.scalars(select(Question.id).where(Question.module_id.in_(mod_ids))).all())
            if mod_ids
            else []
        )
        gids = list(
            session.scalars(
                select(QuestionGroup.id)
                .join(Module, QuestionGroup.module_id == Module.id)
                .where(Module.subject_id == subject.id)
            ).all()
        )
        if old_qids:
            session.execute(
                question_knowledge_point.delete().where(
                    question_knowledge_point.c.question_id.in_(old_qids)
                )
            )
            session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(old_qids)))
            session.query(Question).filter(Question.id.in_(old_qids)).delete(
                synchronize_session=False
            )
        if gids:
            group_qids = list(
                session.scalars(select(Question.id).where(Question.group_id.in_(gids))).all()
            )
            if group_qids:
                session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(group_qids)))
                session.query(Question).filter(Question.id.in_(group_qids)).delete(
                    synchronize_session=False
                )
            session.query(QuestionGroup).filter(QuestionGroup.id.in_(gids)).delete(
                synchronize_session=False
            )
        paper_ids = list(
            session.scalars(select(Paper.id).where(Paper.subject_id == subject.id)).all()
        )
        if paper_ids:
            sec_ids = list(
                session.scalars(select(PaperSection.id).where(PaperSection.paper_id.in_(paper_ids))).all()
            )
            if sec_ids:
                session.execute(delete(PaperQuestion).where(PaperQuestion.section_id.in_(sec_ids)))
                session.query(PaperSection).filter(PaperSection.id.in_(sec_ids)).delete(
                    synchronize_session=False
                )
            session.query(Paper).filter(Paper.id.in_(paper_ids)).delete(synchronize_session=False
            )
        session.flush()
        print(f"  [{sub.code}] 已清旧数据")

    # ---- 模块：章节 + 案例分析 + 论文写作 ----
    chapter_of: dict[str, str] = {}   # module slug → 章节名
    for q in choices:
        ch = knowledge_chapter(q.get("knowledge") or "")
        if not ch:
            ch = slug_chapter(q.get("module") or "")
        if not ch or is_placeholder_knowledge(ch):
            continue
        chapter_of.setdefault(q.get("module") or "", ch)
    chapter_names: list[str] = []
    for ch in chapter_of.values():
        if ch not in chapter_names:
            chapter_names.append(ch)

    mods: dict[str, Module] = {}
    sort = 10
    for i, name in enumerate(sorted(chapter_names), 1):
        mods[name] = ensure_module(session, subject, f"{prefix}c{i:02d}", name, sort)
        sort += 10
    case_mod = ensure_module(session, subject, f"{prefix}case", "案例分析", sort)
    sort += 10
    essay_mod = ensure_module(session, subject, f"{prefix}essay", "论文写作", sort)
    sort += 10
    real_mod = ensure_module(session, subject, f"{prefix}real", "历年真题", sort)
    sort += 10
    mock_mod = ensure_module(session, subject, f"{prefix}mock", "模拟卷", sort)
    session.flush()
    print(f"  [{sub.code}] 模块 {len(chapter_names) + 4} 个")

    # ---- 考点 ----
    kp_rows: dict[str, KnowledgePoint] = {}
    kp_names: list[str] = []
    for q in choices:
        k = (q.get("knowledge") or "").strip()
        if not k or is_placeholder_knowledge(k):
            continue
        if k not in kp_names:
            kp_names.append(k)
    for i, name in enumerate(sorted(kp_names), 1):
        ch = knowledge_chapter(name)
        mod = mods.get(ch)
        if mod is None:
            mod = mods.get(slug_chapter(name)) or real_mod
        kp_rows[name] = upsert_kp(session, mod, name, i)
    session.flush()
    print(f"  [{sub.code}] 考点 {len(kp_rows)} 个")

    # ---- 单选题 ----
    created = skipped = 0
    mb_fixed = 0
    qid_by_src: dict[str, int] = {}
    # 共享材料题组：{题组标题: (gtype, material, format, [题号...])}
    passage_groups: dict[str, dict] = {}
    for q in choices:
        ps = q.get("passage")
        if isinstance(ps, dict) and ps.get("material"):
            passage_groups[ps.get("title") or ""] = ps
    for q in choices:
        src = f"ruankao:{sub.code}:{q['id']}"
        if find_question(session, src):
            skipped += 1
            continue
        ch = knowledge_chapter(q.get("knowledge") or "")
        mod = mods.get(ch) or mods.get(slug_chapter(q.get("module") or "")) or real_mod
        if q.get("sourceType") != "real":
            mod = mock_mod
        opts = q.get("options") or {}
        options = [{"key": k, "text": str(v)} for k, v in sorted(opts.items())]
        stem = sanitize_text(q.get("stem") or "")
        # 一题多空：题干里保留兄弟空 → 学生不知道该填哪个
        # （共享材料题的题干里「（69）」是**材料里的空位编号**，不是作答位 → 跳过改写）
        has_passage = isinstance(q.get("passage"), dict) and q["passage"].get("material")
        claim = None if has_passage else resolve_blank_claim(stem, q.get("questionNo"))
        if claim is not None:
            new_stem = rewrite_blanks(stem, claim)
            if new_stem != stem:
                stem = new_stem
                mb_fixed += 1
        # 共享材料：题干只留「阅读上面的材料，（X）处应填入（ ）」，材料挂题组
        group_id = None
        ps = q.get("passage")
        if isinstance(ps, dict) and ps.get("material"):
            title = ps.get("title") or ""
            grp = session.scalar(
                select(QuestionGroup).where(
                    QuestionGroup.module_id == mod.id,
                    QuestionGroup.title == title,
                )
            )
            if grp is None:
                grp = QuestionGroup(
                    module_id=mod.id,
                    year=year_of(q.get("term")) or None,
                    title=title,
                    material=ps["material"],
                    material_format=ps.get("format") or "text",
                    extra={"gtype": ps.get("gtype") or "reading",
                           "soft_module": "shared_passage"},
                )
                session.add(grp)
                session.flush()
            group_id = grp.id
        row = Question(
            module_id=mod.id,
            qtype="single_choice",
            number=q.get("questionNo"),
            stem=stem,
            options=options,
            answer=q.get("answer"),
            analysis=sanitize_text(q.get("analysis") or "") or None,
            year=year_of(q.get("term")) or None,
            score=1.0,
            source_note=src,
            group_id=group_id,
            raw={
                "term": q.get("term"),
                "module": q.get("module"),
                "knowledge": q.get("knowledge"),
                "source_type": q.get("sourceType"),
                "source_file": q.get("sourceFile"),
            },
        )
        session.add(row)
        session.flush()
        qid_by_src[src] = row.id
        kq = (q.get("knowledge") or "").strip()
        kp = kp_rows.get(kq) if kq and not is_placeholder_knowledge(kq) else None
        if kp is not None:
            session.execute(
                question_knowledge_point.insert().values(
                    question_id=row.id, knowledge_point_id=kp.id
                )
            )
        created += 1
    session.commit()
    print(f"  [{sub.code}] 单选：新建 {created} · 跳过 {skipped} · 多空改写 {mb_fixed}")

    # ---- 案例：大题 = 题组（material=背景），小问 = Question ----
    case_n = 0
    case_groups = 0
    for c in cases:
        if c.get("sourceType") != "real":
            continue
        term = c.get("term") or ""
        title = (c.get("title") or "").strip() or "试题"
        group_title = f"{term} {title}"[:120]
        group = session.scalar(
            select(QuestionGroup).where(
                QuestionGroup.module_id == case_mod.id,
                QuestionGroup.title == group_title,
            )
        )
        if group is None:
            group = QuestionGroup(
                module_id=case_mod.id,
                year=year_of(term) or None,
                title=group_title,
                material=sanitize_text(clean_case_description(c.get("description") or "")) or None,
                extra={"gtype": "case", "soft_module": c.get("module")},
            )
            session.add(group)
            session.flush()
            case_groups += 1
        subs = c.get("subQuestions") or []
        # **上游把小问拆成了两半**：前一半是「题面 + 空壳参考答案」
        # （`### 【参考答案】`，没有正文），后一半才是「答案正文」（上游把
        # 原卷的一道小问当成两条记录存）。落到库里会变成「一道小问有两题、
        # 其中一题没答案」—— 学生看到空的参考答案，那题白做。
        # 修法：把**题面型**记录（prompt 是问题、reference_answer 是空壳）
        # 与**答案型**记录（prompt 就是答案正文）配对：答案正文回填给题面，
        # 答案型记录不入库。
        subs, merged = _merge_case_subs(subs)
        # 小问分值：题面写明的优先，其余按 25 分平摊
        declared = [_declared_score(s.get("prompt") or "") for s in subs]
        scores = distribute(declared, CASE_UNIT_SCORE)
        for si, sq in enumerate(subs, 1):
            src = f"ruankao:{sub.code}:{c['id']}-q{si}"
            if find_question(session, src):
                continue
            prompt = sanitize_text(sq.get("prompt") or "")
            label = (sq.get("question_label") or "").strip()
            session.add(
                Question(
                    module_id=case_mod.id,
                    group_id=group.id,
                    qtype="essay",
                    number=si,
                    stem=f"{label}\n{prompt}".strip() if label else prompt,
                    answer=clean_answer(sq.get("reference_answer") or "") or None,
                    year=year_of(term) or None,
                    score=scores[si - 1] if si - 1 < len(scores) else CASE_UNIT_SCORE,
                    source_note=src,
                    raw={"term": term, "case_title": title, "source_file": c.get("sourceFile")},
                )
            )
            case_n += 1
    session.commit()
    print(f"  [{sub.code}] 案例：新建 {case_n} 个小问 · {case_groups} 个大题组")

    # ---- 论文 ----
    essay_n = 0
    for e in essays:
        if e.get("sourceType") != "real":
            continue
        src = f"ruankao:{sub.code}:{e['id']}"
        if find_question(session, src):
            continue
        term = e.get("term") or ""
        session.add(
            Question(
                module_id=essay_mod.id,
                qtype="essay",
                number=None,
                stem=sanitize_text(
                    f"{(e.get('title') or '').strip()}\n\n{(e.get('prompt') or '').strip()}"
                ),
                answer=clean_answer(e.get("writingPoints") or "") or None,
                year=year_of(term) or None,
                score=ESSAY_UNIT_SCORE,
                source_note=src,
                raw={"term": term, "source_file": e.get("sourceFile")},
            )
        )
        essay_n += 1
    session.commit()
    print(f"  [{sub.code}] 论文：新建 {essay_n} 道")

    # ---- 三块卷 ----
    n_papers = 0

    def ensure_paper(pname: str, year: int, block: str, module: Module,
                     duration: int, total: float, choose: int | None, note: str) -> tuple:
        paper = find_paper(session, subject.id, pname)
        created = False
        if paper is None:
            paper = Paper(
                name=pname,
                year=year,
                subject_id=subject.id,
                duration_minutes=duration,
                total_score=total,
                source="ruankao",
            )
            session.add(paper)
            session.flush()
            sec = PaperSection(
                paper_id=paper.id,
                module_id=module.id,
                name=block,
                sort=1,
                instructions=INSTRUCTIONS[block],
                choose_count=choose,
                choice_note=note,
            )
            session.add(sec)
            session.flush()
            created = True
        else:
            sec = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if sec is None:
                sec = PaperSection(
                    paper_id=paper.id, module_id=module.id, name=block, sort=1,
                    instructions=INSTRUCTIONS[block], choose_count=choose, choice_note=note,
                )
                session.add(sec)
                session.flush()
        return paper, sec, created

    # 5.1 综合知识卷（每期次一张）
    by_term: dict[str, list] = defaultdict(list)
    for q in choices:
        if q.get("sourceType") == "real":
            by_term[q.get("term") or ""].append(q)
    for term in sorted(by_term):
        qs = sorted(by_term[term], key=lambda x: x.get("questionNo") or 0)
        pname = f"{term} {BLOCK_CHOICE}"
        paper, sec, created = ensure_paper(
            pname, year_of(term), BLOCK_CHOICE, real_mod,
            OBJECTIVE_DURATION, OBJECTIVE_TOTAL, None, None,
        )
        if not created:
            continue
        # **按原卷题号排**（不是数组下标）：上游的 questionNo 可能重复或跳号
        # （同一道题在不同源里各存一份），按题号排才能和原卷一致。
        # 排序键加 questionNo + 题干首 12 字做稳定 tiebreak（题号相同时
        # 保持输入顺序，不让 Python 的 sort 变成随机序）。
        for i, q in enumerate(
            sorted(qs, key=lambda x: (x.get("questionNo") or 0, (x.get("stem") or "")[:12])), 1
        ):
            qid = qid_by_src.get(f"ruankao:{sub.code}:{q['id']}")
            if qid is None:
                found = find_question(session, f"ruankao:{sub.code}:{q['id']}")
                qid = found.id if found else None
            if qid is None:
                continue
            session.add(PaperQuestion(question_id=qid, section_id=sec.id, sort=i))
        n_papers += 1
    session.commit()

    # 5.1b 模拟卷（上游的原创模拟题；卷名用「模拟卷N」，不标年份以免被当成真题）
    mock_by_paper: dict[str, list] = defaultdict(list)
    for q in choices:
        if q.get("sourceType") == "mock":
            mock_by_paper[q.get("paper") or q.get("term") or "模拟卷"].append(q)
    for pname0 in sorted(mock_by_paper):
        qs = mock_by_paper[pname0]
        pname = f"{pname0} {BLOCK_CHOICE}"
        paper, sec, created = ensure_paper(
            pname, 2026, BLOCK_CHOICE, mock_mod,
            OBJECTIVE_DURATION, OBJECTIVE_TOTAL, None,
            "单项选择题，每题 1 分。（原创模拟卷，非真题）",
        )
        if not created:
            continue
        for i, q in enumerate(
            sorted(qs, key=lambda x: (x.get("questionNo") or 0, (x.get("stem") or "")[:12])), 1
        ):
            qid = qid_by_src.get(f"ruankao:{sub.code}:{q['id']}")
            if qid is None:
                found = find_question(session, f"ruankao:{sub.code}:{q['id']}")
                qid = found.id if found else None
            if qid is None:
                continue
            session.add(PaperQuestion(question_id=qid, section_id=sec.id, sort=i))
        n_papers += 1
    session.commit()

    # 5.2 案例卷（每期次一张）
    real_cases_by_term: dict[str, list] = defaultdict(list)
    for c in cases:
        if c.get("sourceType") == "real":
            real_cases_by_term[c.get("term") or ""].append(c)
    for term in sorted(real_cases_by_term):
        pname = f"{term} {BLOCK_CASE}"
        n_cases = len(real_cases_by_term[term])
        note = (
            f"本部分共 {n_cases} 道案例，每道 {CASE_UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {CASE_BLOCK_TOTAL:g} 分）。"
        )
        paper, sec, created = ensure_paper(
            pname, year_of(term), BLOCK_CASE, case_mod,
            CASE_DURATION, CASE_BLOCK_TOTAL, None, note,
        )
        sort_i = 0
        for c in real_cases_by_term[term]:
            subs = session.scalars(
                select(Question).where(
                    Question.source_note.like(f"ruankao:{sub.code}:{c['id']}-q%")
                ).order_by(Question.id)
            ).all()
            for sq in subs:
                if created:
                    session.add(
                        PaperQuestion(question_id=sq.id, section_id=sec.id, sort=sort_i)
                    )
                sort_i += 1
        if sort_i == 0:
            if created:
                session.query(PaperQuestion).filter(PaperQuestion.section_id == sec.id).delete(
                    synchronize_session=False
                )
                session.query(PaperSection).filter(PaperSection.id == sec.id).delete(
                    synchronize_session=False
                )
                session.query(Paper).filter(Paper.id == paper.id).delete(
                    synchronize_session=False
                )
            continue
        # **卷面满分 = 本卷实际收录的大题数 × 25**（考试口径一场 3 道 = 75 分）。
        # 上游有些期次只收录了 1~2 道案例（回忆版不全）—— 那就把卷面满分改成
        # 实际收录的分值之和，**不能**仍写 75（否则报告页出现「满分 75、
        # 实到 25」的假缺口）。
        actual = round(
            sum(
                float(sq.score or 0)
                for c in real_cases_by_term[term]
                for sq in session.scalars(
                    select(Question).where(
                        Question.source_note.like(f"ruankao:{sub.code}:{c['id']}-q%")
                    )
                ).all()
            ),
            1,
        )
        if actual and abs(actual - CASE_BLOCK_TOTAL) > 0.05:
            paper.total_score = actual
            sec.choice_note = (
                f"本部分共 {n_cases} 道案例，每道 {CASE_UNIT_SCORE:g} 分，全部作答"
                f"（该部分满分 {actual:g} 分）。"
                + (
                    f"注：本期只收录了 {n_cases} 道案例（原卷 3 道），"
                    f"卷面满分按实收录分值计。"
                    if n_cases < 3
                    else ""
                )
            )
        if created:
            n_papers += 1
    session.commit()

    # 5.3 论文卷（每期次一张，N 选 1）
    essays_by_term: dict[str, list] = defaultdict(list)
    for e in essays:
        if e.get("sourceType") == "real":
            essays_by_term[e.get("term") or ""].append(e)
    for term in sorted(essays_by_term):
        n_essays = len(essays_by_term[term])
        pname = f"{term} {BLOCK_ESSAY}"
        note = (
            f"真题是任选 1 道论文作答（每道 {ESSAY_UNIT_SCORE:g} 分，本部分满分 "
            f"{ESSAY_BLOCK_TOTAL:g} 分）；本题库共收录 {n_essays} 道候选，"
            f"按考试规则任选其一作答。"
        )
        paper, sec, created = ensure_paper(
            pname, year_of(term), BLOCK_ESSAY, essay_mod,
            ESSAY_DURATION, ESSAY_BLOCK_TOTAL, ESSAY_CHOOSE, note,
        )
        if not created:
            continue
        for i, e in enumerate(essays_by_term[term], 1):
            qid = qid_by_src.get(f"ruankao:{sub.code}:{e['id']}")
            if qid is None:
                found = find_question(session, f"ruankao:{sub.code}:{e['id']}")
                qid = found.id if found else None
            if qid is None:
                continue
            session.add(PaperQuestion(question_id=qid, section_id=sec.id, sort=i))
        n_papers += 1
    session.commit()
    print(f"  [{sub.code}] 卷：新建 {n_papers} 套")

    return {"choices": created, "cases": case_n, "essays": essay_n, "papers": n_papers}


_SCORE_DECL = re.compile(r"[（(]\s*(\d{1,3}(?:\.\d)?)\s*分\s*[)）]")
# 上游的空壳参考答案（只有标题，没有正文）
_SHELL_ANSWER = re.compile(r"^#{0,6}\s*【\s*参考答案\s*】\s*$")


def _merge_case_subs(subs: list[dict]) -> tuple[list[dict], int]:
    """把上游「题面 + 空壳答案」「答案正文」两半记录合并回一道小问。

    上游的某些案例把一道小问拆成了**两组**记录（按 question_label 配对）：
      * 第一组：prompt = 题目（"请说明什么是派生属性？…"），
        reference_answer = "### 【参考答案】"（空壳）；
      * 第二组：prompt = 答案正文（"可以从其它属性得来的属性就叫派生属性…"），
        reference_answer = 同正文。

    配对键 = **question_label**（上游两组的 label 相同：都是「问题3」）。
    label 缺失或对不上 → **不合并**（宁可留空壳，也不配错答案）。

    合并后：一条小问（prompt = 题面，reference_answer = 答案正文）。

    返回 (合并后的列表, 合并掉的小问数)。
    """
    if not subs:
        return subs, 0
    shells: dict[str, dict] = {}     # label → 题面型记录
    bodies: dict[str, dict] = {}     # label → 答案型记录
    order: list[str] = []
    for sq in subs:
        p = (sq.get("prompt") or "").strip()
        ra = (sq.get("reference_answer") or "").strip()
        label = (sq.get("question_label") or "").strip()
        if not label:
            continue
        if _SHELL_ANSWER.match(ra) and p:
            if label not in shells:
                shells[label] = sq
                order.append(label)
        elif label not in bodies and p and not _looks_like_question(p):
            bodies[label] = sq
    pairs = [lb for lb in order if lb in bodies]
    if not pairs:
        return subs, 0
    # 移除：所有「题面型」记录（它们被合并进新记录）+ 所有「答案正文型」记录
    # （它们是同一道题的两份副本 —— 上游对同一道题存了两份：
    #   一份 prompt=题面/ref=答案，一份 prompt=答案正文/ref=答案正文）
    merged_set: set[int] = set()
    for lb in pairs:
        merged_set.add(id(shells[lb]))
    for lb in pairs:
        for sq in subs:
            sl = (sq.get("question_label") or "").strip()
            if sl != lb:
                continue
            p = (sq.get("prompt") or "").strip()
            ra = (sq.get("reference_answer") or "").strip()
            if _SHELL_ANSWER.match(ra) or (p and not _looks_like_question(p)):
                merged_set.add(id(sq))
    # **同 label 的多条记录要一起去重**（上游把同一道题存了两份：
    # 一份 prompt=题面/ref=答案，一份 prompt=答案正文/ref=答案正文）。
    # 合并后一条小问只留**题面型**那条（题面 = 真正的提问），
    # 其余同 label 的记录全部去掉（否则卷上会出现两道一模一样的小问）。
    by_label: dict[str, list[dict]] = {}
    for sq in subs:
        lb = (sq.get("question_label") or "").strip()
        if lb:
            by_label.setdefault(lb, []).append(sq)
    for lb, group in by_label.items():
        if len(group) < 2:
            continue
        # 题面型记录（空壳答案）为准；没有就用「像题目」的那条
        shell_rec = next(
            (g for g in group if _SHELL_ANSWER.match((g.get("reference_answer") or "").strip())),
            None,
        )
        keep = shell_rec
        if keep is None:
            q_rec = next((g for g in group if _looks_like_question((g.get("prompt") or "").strip())), None)
            keep = q_rec or group[0]
        for g in group:
            if g is not keep:
                merged_set.add(id(g))
    out: list[dict] = []
    merged = 0
    for sq in subs:
        if id(sq) in merged_set:
            continue
        out.append(sq)
    for lb in order:
        a = shells.get(lb)
        if a is None:
            continue
        b = bodies.get(lb)
        if b is None:
            out.append(a)
            continue
        out.append(
            {
                "question_label": a.get("question_label"),
                "prompt": (a.get("prompt") or "").strip(),
                "reference_answer": (b.get("prompt") or "").strip(),
            }
        )
        merged += 1
    return out, merged


_QUESTION_MARK = re.compile(r"[？?]|请|试述|说明|指出|简述|列举|描述|分析|判断|填写|选择")


def _looks_like_question(text: str) -> bool:
    """文本像「题目」还是像「答案正文」。"""
    t = (text or "").strip()
    if not t:
        return False
    if len(t) > 120:
        return False
    return bool(_QUESTION_MARK.search(t))


def _declared_score(prompt: str) -> float | None:
    """小问题面里写明的分值（「（8分）」）；没有则 None。"""
    m = _SCORE_DECL.search(prompt or "")
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def main(only: str | None, reset: bool, pipeline: bool = False) -> None:
    if pipeline:
        # **完整管线**（导入 + 案例/论文重建 + 多空归属 + 抽组 + 去重 + 清洗
        # + rubric 回填 + 配图本地化）—— 这是服务器部署要跑的那一条，
        # 见 `app/core/soft_pipeline.py`。
        from app.core.soft_pipeline import run_pipeline

        run_pipeline(reset=reset, only=only)
        return
    targets = [s for s in SUBJECTS if not only or s.code == only]
    if not targets:
        raise SystemExit(f"未知科目：{only}")
    with SessionLocal() as session:
        for sub in targets:
            print(f"\n=== 导入 {sub.name}（{sub.code}）===")
            bank = load_bank(sub)
            import_subject(session, sub, bank, reset)
    print("\n软考高级资格导入完成 ✅")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="只导一个科目（analyst/architect/network/planner）")
    ap.add_argument("--reset", action="store_true", help="先清该科目旧数据再重导")
    ap.add_argument("--pipeline", action="store_true", help="跑完整数据管线（部署用）")
    args = ap.parse_args()
    main(args.only, args.reset, args.pipeline)
