"""软考高项（信息系统项目管理师）题库导入：ruankao 开源题库 → 本平台数据模型。

数据源：data/raw/ruankao/data/banks/itpm.json（awesome-ruankao 真题与章节题，
仅个人学习用途，原始仓库 data 目录不入 git）。

**本脚本的角色（2026-12-21 明确）**
--------------------------------------
它是**引导脚本**：建科目 / 模块 / 考点，并把 itpm.json 的题灌进题库。
它**不是**客观卷与主观卷的最终所有者：

  * 客观卷（综合知识）：所有者是 `rebuild_gaoxiang_objective_papers.py`
    —— 多源聚类去重 + 人工核对的补缺题 + 答案裁决表，题号是原卷题号。
  * 案例卷：所有者是 `fix_gaoxiang_case_papers.py`（大题=题组，小问分值和正好 25）。
  * 论文卷：所有者是 `fix_gaoxiang_essay_papers.py`。

**在已跑完整条流水线的库上再跑本脚本会产生重复数据**
（客观题、案例子题、论文题各来一遍，且 extra 补题会另建两张平行卷）。
所以这里加了 `--bootstrap-only`：只建科目/模块/考点，不灌题、不建卷。
新建库（空库）时仍然可以照常跑完整流程。

用法（backend 目录）：
  .venv/bin/python -I scripts/import_gaoxiang.py                # 完整导入（空库首次）
  .venv/bin/python -I scripts/import_gaoxiang.py --bootstrap-only  # 只建结构，不灌题
  .venv/bin/python -I scripts/import_gaoxiang.py --reset       # 清高项域数据后重导
幂等：按 source_note='ruankao:'+原始id 查重，重复导入跳过；--reset 只删高项域数据后重导。
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_lookup import find_paper  # noqa: E402
from app.models import (  # noqa: E402
    KnowledgePoint, Module, Paper, PaperQuestion, PaperSection, Question,
    QuestionGroup, Subject, question_knowledge_point,
)

_ROOT = Path(__file__).resolve().parents[2]
BANK = _ROOT / "data/raw/ruankao/data/banks/itpm.json"
if not BANK.exists():
    # 服务器/无 data/raw 环境：随 git 走的 fixtures 副本
    BANK = Path(__file__).resolve().parent / "fixtures" / "itpm.json"
SUBJECT_CODE = "gaoxiang"
SUBJECT_NAME = "信息系统项目管理师"
GENERIC_CHAPTERS = {"历年真题", "模拟密卷"}  # 非教程章，真题/模拟卷的 module 占位
TERM_YEAR = re.compile(r"(\d{4})年")
FIXED_MODULES = [("case", "案例分析"), ("essay", "论文写作"), ("real", "历年真题"), ("mock", "模拟密卷")]


def norm_chapter(module: str) -> str:
    """module 全路径 → 一级教程章名；卷名（年份/《》/历年真题/模拟密卷）与英文 id 返回空（归真题池）。"""
    first = (module or "").split(" / ")[0].strip()
    if (
        not first
        or first in GENERIC_CHAPTERS
        or TERM_YEAR.match(first)
        or first.startswith("《")
        or not re.search(r"[\u4e00-\u9fff]", first)
    ):
        return ""
    return first


def year_of(term: str) -> int:
    m = TERM_YEAR.search(term or "")
    return int(m.group(1)) if m else 0


def ensure_subject(session) -> Subject:
    sub = session.scalar(select(Subject).where(Subject.code == SUBJECT_CODE))
    if sub is None:
        sub = Subject(code=SUBJECT_CODE, name=SUBJECT_NAME, track="gaoxiang")
        session.add(sub)
        session.flush()
    else:
        sub.track = "gaoxiang"
    return sub


def ensure_module(session, subject, code, name, sort):
    mod = session.scalar(
        select(Module).where(Module.subject_id == subject.id, Module.code == code)
    )
    if mod is None:
        mod = Module(subject_id=subject.id, code=code, name=name, sort=sort)
        session.add(mod)
        session.flush()
    return mod


def find_question(session, source_id: str):
    return session.scalar(
        select(Question).where(Question.source_note == source_id)
    )


def upsert_kp(session, module, name: str, sort: int):
    kp = session.scalar(
        select(KnowledgePoint).where(
            KnowledgePoint.module_id == module.id, KnowledgePoint.name == name
        )
    )
    if kp is None:
        kp = KnowledgePoint(
            module_id=module.id,
            code=f"gx_kp_{abs(hash(name)) % 10**8:08d}",
            name=name[:128],
            sort=sort,
        )
        session.add(kp)
        session.flush()
    if kp.description is None:
        try:
            from app.core.kp_content_data import KP_CONTENT

            kp.description = KP_CONTENT.get(("gaoxiang", name))
        except ImportError:
            pass
    return kp


def main(reset: bool, bootstrap_only: bool = False) -> None:
    bank = json_load()
    choices, cases, essays = bank["choices"], bank["cases"], bank["essays"]

    with SessionLocal() as session:
        subject = ensure_subject(session)
        session.flush()

        if reset:
            # 只清高项域：题按**所属模块**收窄（不按 source_note 前缀——
            # 新接入的软考科目也用 ruankao: 前缀，按前缀删会连别人的题一起删）。
            gx_mod_ids = list(
                session.scalars(
                    select(Module.id).where(Module.subject_id == subject.id)
                ).all()
            )
            old_ids = session.scalars(
                select(Question.id).where(Question.module_id.in_(gx_mod_ids))
            ).all() if gx_mod_ids else []
            gx_group_ids = session.scalars(
                select(QuestionGroup.id).join(
                    Module, QuestionGroup.module_id == Module.id
                ).join(Subject, Module.subject_id == Subject.id).where(
                    Subject.code == SUBJECT_CODE,
                    QuestionGroup.extra["gtype"].astext == "case",
                )
            ).all()
            if old_ids:
                session.execute(
                    question_knowledge_point.delete().where(
                        question_knowledge_point.c.question_id.in_(old_ids)
                    )
                )
                session.execute(
                    PaperQuestion.__table__.delete().where(
                        PaperQuestion.question_id.in_(old_ids)
                    )
                )
                session.query(Question).filter(Question.id.in_(old_ids)).delete(
                    synchronize_session=False
                )
            # 案例组每次导入重建，旧组必须清（否则残留无子题孤儿组）
            # 以及幂等跑时代清理：无题引用的 case 组（历史 bug 翻倍残留）
            orphan_groups = session.scalars(
                select(QuestionGroup.id).where(
                    *( [QuestionGroup.id.in_(gx_group_ids)] if gx_group_ids else [] ),
                    ~QuestionGroup.questions.any(),
                )
            ).all()
            if orphan_groups:
                session.query(QuestionGroup).filter(
                    QuestionGroup.id.in_(orphan_groups)
                ).delete(synchronize_session=False)
                session.query(QuestionGroup).filter(
                    QuestionGroup.id.in_(gx_group_ids)
                ).delete(synchronize_session=False)
            # 先删 sections（有 FK），再删卷
            # **只删高项自己的卷**：软考五个资格的 source 都是 'ruankao'，
            # 按 source 全删会把新接入的科目（分析师/架构师/网规师/规管师）的卷整批删光。
            from app.models import PaperSection as _PSDel  # noqa
            old_paper_ids = session.scalars(
                select(Paper.id).where(
                    Paper.subject_id == subject.id, Paper.source == "ruankao"
                )
            ).all()
            if old_paper_ids:
                session.execute(
                    _PSDel.__table__.delete().where(
                        PaperSection.paper_id.in_(old_paper_ids)
                    )
                )
                session.query(Paper).filter(Paper.id.in_(old_paper_ids)).delete(
                    synchronize_session=False
                )
            session.flush()
            print(f"已清高项旧题 {len(old_ids)} 道")

        # ---- 模块：教程章（章节题第一段） + 案例/论文固定模块 ----
        chapters = []
        seen = set()
        for q in choices:
            ch_name = norm_chapter(q.get("module"))
            if ch_name and ch_name not in seen:
                seen.add(ch_name)
                chapters.append(ch_name)
        mods = {}
        sort = 10
        for idx, name in enumerate(chapters, 1):
            mods[name] = ensure_module(session, subject, f"gx_c{idx:02d}", name, sort)
            sort += 10
        for code, name in FIXED_MODULES:
            mods[name] = ensure_module(session, subject, f"gx_{code}", name, sort)
            sort += 10
        # 清孤儿/脏模块：本科目下没有题挂靠、也不在本次集合中的（历史残留）
        keep_ids = {m.id for m in mods.values()}
        from app.models import Question as _Q
        for m in session.scalars(
            select(Module).where(Module.subject_id == subject.id)
        ).all():
            if m.id in keep_ids:
                continue
            has_q = session.scalar(select(_Q.id).where(_Q.module_id == m.id).limit(1))
            if has_q is None:
                session.execute(
                    question_knowledge_point.delete().where(
                        question_knowledge_point.c.knowledge_point_id.in_(
                            select(KnowledgePoint.id).where(KnowledgePoint.module_id == m.id)
                        )
                    )
                )
                session.query(KnowledgePoint).filter(KnowledgePoint.module_id == m.id).delete(
                    synchronize_session=False
                )
                session.query(Module).filter(Module.id == m.id).delete(synchronize_session=False)
            else:
                # 有题的脏模块（如旧版误挂的模拟卷名章）：题迁移到正确池后删除
                target = mods.get("模拟密卷") if m.name.startswith("《") else mods["历年真题"]
                session.execute(
                    _Q.__table__.update().where(_Q.module_id == m.id).values(module_id=target.id)
                )
                session.execute(
                    KnowledgePoint.__table__.update().where(
                        KnowledgePoint.module_id == m.id
                    ).values(module_id=target.id)
                )
                session.query(Module).filter(Module.id == m.id).delete(synchronize_session=False)

        # 清无题引用的案例组（历史组创建未查重导致翻倍的残留）
        orphan_case = session.scalars(
            select(QuestionGroup.id).join(
                Module, QuestionGroup.module_id == Module.id
            ).join(Subject, Module.subject_id == Subject.id).where(
                Subject.code == SUBJECT_CODE,
                QuestionGroup.extra["gtype"].astext == "case",
                ~QuestionGroup.questions.any(),
            )
        ).all()
        if orphan_case:
            session.query(QuestionGroup).filter(
                QuestionGroup.id.in_(orphan_case)
            ).delete(synchronize_session=False)
            session.flush()

        session.flush()
        print(f"模块 {len(mods)} 个：{list(mods)}")

        # ---- 考点：knowledge 全路径去重，挂到首段匹配模块 ----
        kp_names, kp_seen = [], set()
        for q in choices:
            k = (q.get("knowledge") or "").strip()
            if not k or k in kp_seen or TERM_YEAR.match(k.split(" / ")[0]):
                continue
            # 占位考点（首段=历年真题/模拟密卷/卷名）不建考点，真题题挂到具体考点才有意义
            first_seg = k.split(" / ")[0].strip()
            if first_seg in GENERIC_CHAPTERS or first_seg.startswith("《") or not re.search(r"[\u4e00-\u9fff]", first_seg):
                continue
            kp_seen.add(k)
            kp_names.append(k)
        kp_rows = {}
        for i, name in enumerate(sorted(kp_names), 1):
            chapter = name.split(" / ")[0].strip()
            mod = mods.get(chapter) or mods["历年真题"]
            kp_rows[name] = upsert_kp(session, mod, name, i)
        session.flush()
        print(f"考点 {len(kp_rows)} 个")

        if bootstrap_only:
            # 只建结构（科目/模块/考点），不灌题、不建卷 —— 卷与题由各自的所有者脚本负责
            # （客观卷 rebuild_gaoxiang_objective_papers.py / 案例卷 fix_gaoxiang_case_papers.py
            #   / 论文卷 fix_gaoxiang_essay_papers.py）。
            session.commit()
            print("bootstrap-only：只建科目/模块/考点，跳过灌题与建卷 ✅")
            return

        # ---- 综合知识选择题 ----
        created = skipped = 0
        qid_by_src = {}
        for q in choices:
            src = f"ruankao:{q['id']}"
            if find_question(session, src):
                skipped += 1
                continue
            first_seg = (q.get("module") or "").split(" / ")[0].strip()
            chapter = norm_chapter(q.get("module"))
            mod = mods.get(chapter) or mods.get(first_seg) or mods["历年真题"]
            opts = q.get("options") or {}
            options = [{"key": k, "text": str(v)} for k, v in sorted(opts.items())]
            row = Question(
                module_id=mod.id,
                qtype="single_choice",
                number=q.get("questionNo"),
                stem=q.get("stem") or "",
                options=options,
                answer=q.get("answer"),
                analysis=(q.get("analysis") or None) or None,
                year=year_of(q.get("term")) or None,
                score=1.0,
                source_note=src,
                raw={"term": q.get("term"), "module": q.get("module"),
                     "source_file": q.get("sourceFile"), "answer_source": q.get("answerSource"),
                     "source_type": q.get("sourceType")},
            )
            session.add(row)
            session.flush()
            qid_by_src[src] = row.id
            kq = (q.get("knowledge") or "").strip()
            kq_first = kq.split(" / ")[0].strip()
            kp = kp_rows.get(kq) if kq and kq_first not in GENERIC_CHAPTERS and not kq_first.startswith("《") else None
            if kp is not None:
                session.execute(
                    question_knowledge_point.insert().values(
                        question_id=row.id, knowledge_point_id=kp.id
                    )
                )
            created += 1
        session.commit()
        print(f"综合知识题：新建 {created} · 跳过 {skipped}")

        # ---- 真题卷（papers，按期次） ----
        by_term = defaultdict(list)
        for q in choices:
            if q.get("sourceType") == "real":
                by_term[q["term"]].append(q)
        papers = 0
        for term in sorted(by_term):
            if find_paper(session, subject.id, f"{term} 综合知识"):
                continue
            qs = sorted(by_term[term], key=lambda x: x.get("questionNo") or 0)
            paper = Paper(
                name=f"{term} 综合知识",
                year=year_of(term),
                subject_id=subject.id,
                duration_minutes=150,
                total_score=75,
                source="ruankao",
            )
            session.add(paper)
            session.flush()
            section = PaperSection(
                paper_id=paper.id, module_id=mods["历年真题"].id,
                name="综合知识", sort=1,
                instructions="单项选择题，每题 1 分。从 A/B/C/D 中选择最恰当的一项。",
            )
            session.add(section)
            session.flush()
            for sort_i, q in enumerate(qs):
                qid = qid_by_src.get(f"ruankao:{q['id']}") or find_question(session, f"ruankao:{q['id']}").id
                session.add(PaperQuestion(
                    question_id=qid, section_id=section.id,
                    sort=sort_i, group_id=None,
                ))
            papers += 1
        session.commit()
        print(f"真题卷：新建 {papers} 套")

        # ---- 案例题（group=背景材料，子题=essay 带参考答案） ----
        case_mod = mods["案例分析"]
        case_n = case_skip = 0
        for c in cases:
            desc = c.get("description") or ""
            group = session.scalar(
                select(QuestionGroup).where(
                    QuestionGroup.module_id == case_mod.id,
                    QuestionGroup.title == f"{c.get('term', '')} {c.get('title', '')}".strip()[:120],
                ).limit(1)
            )
            if group is not None:
                continue  # 组已存在（子题亦按 source_note 查重），幂等跳过
            group = QuestionGroup(
                module_id=case_mod.id,
                year=year_of(c.get("term")),
                title=f"{c.get('term', '')} {c.get('title', '')}".strip()[:120],
                material=desc or None,
                extra={"gtype": "case", "ruankao_module": c.get("module")},
            )
            session.add(group)
            session.flush()
            subs = c.get("subQuestions") or []
            per_score = round((75 / max(len(subs), 1)) * 10) / 10
            for si, subq in enumerate(subs, 1):
                src = f"ruankao:{c['id']}-q{si}"
                if find_question(session, src):
                    case_skip += 1
                    continue
                session.add(Question(
                    module_id=case_mod.id,
                    group_id=group.id,
                    qtype="essay",
                    number=si,
                    stem=f"{subq.get('question_label', '')}\n{subq.get('prompt', '')}".strip(),
                    answer=(subq.get("reference_answer") or "") or None,
                    year=year_of(c.get("term")) or None,
                    score=per_score,
                    source_note=src,
                    raw={"term": c.get("term"), "case_title": c.get("title"),
                         "source_file": c.get("sourceFile")},
                ))
                case_n += 1
        session.commit()
        print(f"案例子题：新建 {case_n} · 跳过 {case_skip}")

        # ---- 论文题（写作要点=参考答案） ----
        essay_mod = mods["论文写作"]
        essay_n = essay_skip = 0
        for e in essays:
            src = f"ruankao:{e['id']}"
            if find_question(session, src):
                essay_skip += 1
                continue
            session.add(Question(
                module_id=essay_mod.id,
                qtype="essay",
                number=None,
                stem=f"{e.get('title', '')}\n\n{e.get('prompt', '')}".strip(),
                answer=(e.get("writingPoints") or "") or None,
                year=year_of(e.get("term")) or None,
                score=75,
                source_note=src,
                raw={"term": e.get("term"), "source_file": e.get("sourceFile"),
                     "answer_source": e.get("answerSource")},
            ))
            essay_n += 1
        session.commit()
        print(f"论文题：新建 {essay_n} · 跳过 {essay_skip}")

        # ---- 案例卷 / 论文卷（高项考试大纲三块之二；主观题交卷走 AI 批改） ----
        def build_subjective_paper(kind_name, rows_, duration, instr):
            from app.models import PaperSection as _PS
            by_term2 = defaultdict(list)
            for r in rows_:
                by_term2[r.get("term")].append(r)
            n_papers = 0
            for term in sorted(by_term2):
                pname = f"{term} {kind_name}"
                if find_paper(session, subject.id, pname):
                    continue
                paper = Paper(
                    name=pname, year=year_of(term), subject_id=subject.id,
                    duration_minutes=duration, total_score=75, source="ruankao",
                )
                session.add(paper)
                session.flush()
                sec = _PS(
                    paper_id=paper.id, module_id=mods["论文写作" if kind_name=="论文" else "案例分析"].id,
                    name=kind_name, sort=1, instructions=instr,
                )
                session.add(sec)
                session.flush()
                for sort_i, q in enumerate(sorted(by_term2[term], key=lambda x: x.get("id"))):
                    qid = qid_by_src.get(f"ruankao:{q['id']}")
                    if qid is None:
                        found = find_question(session, f"ruankao:{q['id']}")
                        qid = found.id if found else None
                    if qid is None:
                        continue
                    session.add(PaperQuestion(question_id=qid, section_id=sec.id, sort=sort_i))
                n_papers += 1
            session.commit()
            return n_papers

        # 案例卷：每案例的子题按 source_note 前缀回查（qid_by_src 只含综合知识题）
        real_cases = [c for c in cases if c.get("sourceType") == "real"]
        by_term3 = defaultdict(list)
        for c in real_cases:
            by_term3[c.get("term")].append(c)
        n_case = 0
        for term in sorted(by_term3):
            pname = f"{term} 案例分析"
            if find_paper(session, subject.id, pname):
                continue
            paper = Paper(
                name=pname, year=year_of(term), subject_id=subject.id,
                duration_minutes=90, total_score=75, source="ruankao",
            )
            session.add(paper)
            session.flush()
            sec = PaperSection(
                paper_id=paper.id, module_id=mods["案例分析"].id,
                name="案例分析", sort=1,
                instructions="案例分析：阅读背景材料，回答各小问。主观题交卷后可用 AI 批改对照参考答案。",
            )
            session.add(sec)
            session.flush()
            sort_i = 0
            for c in sorted(by_term3[term], key=lambda x: x["id"]):
                subs_db = session.scalars(
                    select(Question).where(
                        Question.source_note.like(f"ruankao:{c['id']}-q%")
                    ).order_by(Question.id)
                ).all()
                for sq in subs_db:
                    session.add(PaperQuestion(question_id=sq.id, section_id=sec.id, sort=sort_i))
                    sort_i += 1
            if sort_i == 0:
                # 一题都没有就不留空卷
                session.query(Paper).filter(Paper.id == paper.id).delete(synchronize_session=False)
                session.query(PaperSection).filter(PaperSection.paper_id == paper.id).delete(synchronize_session=False)
                continue
            n_case += 1
        session.commit()

        n_essay = build_subjective_paper(
            "论文",
            [e for e in essays if e.get("sourceType") == "real"],
            120,
            "论文：从当期试题中任选一题，按规定结构写作。交卷后可用 AI 批改对照写作要点。",
        )
        print(f"案例卷：新建 {n_case} 套 · 论文卷：新建 {n_essay} 套")

        # ---- fixtures/itpm_extra.json：信管网 DOCX + awesome md 的解析产物（随 git 走） ----
        extra_path = Path(__file__).resolve().parent / "fixtures" / "itpm_extra.json"
        if extra_path.exists():
            import json as _json

            extra = _json.loads(extra_path.read_text(encoding="utf-8"))
            merged = 0
            for term, qs in extra.items():
                pname = f"{term} 综合知识"
                paper = find_paper(session, subject.id, pname)
                if paper is None:
                    paper = Paper(
                        name=pname, year=year_of(term), subject_id=subject.id,
                        duration_minutes=150, total_score=75, source="ruankao",
                    )
                    session.add(paper)
                    session.flush()
                    sec = PaperSection(
                        paper_id=paper.id, module_id=mods["历年真题"].id,
                        name="综合知识", sort=1,
                        instructions="单项选择题，每题 1 分。回忆版合集，部分批次题目。",
                    )
                    session.add(sec)
                    session.flush()
                    existing_nos = set()
                else:
                    sec = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
                    existing_nos = {
                        qq.number
                        for qq in session.scalars(
                            select(Question).join(PaperQuestion, PaperQuestion.question_id == Question.id)
                            .where(PaperQuestion.section_id == sec.id)
                        ).all()
                    }
                for q in qs:
                    if q["no"] in existing_nos:
                        continue
                    src = f"extra:{term}:{q['no']}"
                    if session.scalar(select(Question.id).where(Question.source_note == src)):
                        continue
                    row = Question(
                        module_id=mods["历年真题"].id,
                        qtype="single_choice",
                        number=q["no"],
                        stem=q["stem"],
                        options=[{"key": k, "text": q["options"][k]} for k in "ABCD"],
                        answer=q["answer"],
                        analysis=q.get("analysis"),
                        year=year_of(term),
                        score=1.0,
                        source_note=src,
                        raw={"term": term, "source_type": "real", "via": "fixtures"},
                    )
                    session.add(row)
                    session.flush()
                    max_sort = session.scalar(
                        select(PaperQuestion.sort).where(PaperQuestion.section_id == sec.id)
                        .order_by(PaperQuestion.sort.desc()).limit(1)
                    )
                    session.add(PaperQuestion(question_id=row.id, section_id=sec.id, sort=(max_sort or 0) + 1))
                    merged += 1
                session.commit()
            print(f"fixtures 补题/建卷：合并 {merged} 道")

        print("高项导入完成 ✅")


def json_load():
    import json
    return json.loads(BANK.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="先删高项域旧数据再重导")
    ap.add_argument(
        "--bootstrap-only",
        action="store_true",
        help="只建科目/模块/考点，不灌题不建卷（已跑过完整流水线的库用这个）",
    )
    args = ap.parse_args()
    main(args.reset, args.bootstrap_only)
