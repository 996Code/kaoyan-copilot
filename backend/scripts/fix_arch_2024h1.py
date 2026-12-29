"""架构师 2024 上半年：**按权威 PDF 校正**这一场真题（题号 / 答案 / 题干 / 选项 / 共享材料）。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
DB 里这一场的题是**两个上游按「同一题号」合并**的结果：

  * awesome-ruankao：#63-67 与 #68-75 是**上游自己重构的题**（它的「数据来源表」里
    写着「第63-67题 …知识点重构」「第68-75题 …历年英语题型模式重构」），
    #68-75 那两段英文（software engineering / software architecture）**根本不是
    这一场真题**；
  * hongge：#66 起是**另一套题号**（#66 TBAC / #67 灾难恢复 / #68 乳制品 /
    #69-70 作业A~H / #71-75 data dictionary）。

合并键是 `(term, questionNo)` → **同号覆盖** → 两边同号互相顶掉。
结果：DB 的 75 道题题号整体错位、10 道答案与权威答案不一致、13 道是上游
重构/别场题、还有 13 道真题根本没进库。

**权威依据**：环球网校第三方试卷 PDF（`oss-hqwx-video.hqwx.com`），它带
「选择题解析」与**参考答案**，答案与解析自洽（已逐条核对）。

**这个脚本做什么**
1. 解析 PDF（`scripts/arch_pdf.py`）→ 75 题的题干/选项/答案/解析；
2. 按**内容**（选项集合优先、题干相似度兜底）把 PDF 题与 DB 题一一对应；
3. 校正：
   * 题号 → PDF 的真实题号（`source_note` 的 `-NNN` 后缀同步改）；
   * 答案 → PDF 参考答案；解析 → PDF「试题分析」正文；
   * 题干/选项 → PDF 原文；
   * **两段共享材料**（#69-70 作业表、#71-75 data dictionary）→ 建题组，
     材料只渲染一次，题干改成「阅读上面的材料，（X）处应填入（ ）」；
   * PDF 有、DB 无的题 → **新建**；
   * DB 有、PDF 无的题（上游重构题）→ **删除**（连带卷内条目与题组）；
4. 重排卷内顺序（`paper_questions.sort`）= 题号；
5. 同步修正 **fixture**（`scripts/fixtures/ruankao_architect.json`）与
   **本地题库**（`data/raw/ruankao/data/bank.json`）→ 重部署不丢。

用法（backend 目录）：
    pdftotext -layout <试卷>.pdf <试卷>.txt
    .venv/bin/python -I scripts/fix_arch_2024h1.py --pdf <试卷>.txt            # 审计
    .venv/bin/python -I scripts/fix_arch_2024h1.py --pdf <试卷>.txt --apply    # 落库
    .venv/bin/python -I scripts/fix_arch_2024h1.py --pdf <试卷>.txt --apply --sync-sources
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
    Subject,
    question_knowledge_point,
)
from scripts.arch_pdf import parse_pdf  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TERM = "2024年上半年"
CODE = "architect"

# ---------------------------------------------------------------- 共享材料
# 长材料段 → (题组标题, gtype, {题号: 空位标记}, 材料来源题号, 材料后处理)
#   #69-70：8 个作业 A~H 的表格（材料含 2 处空，PDF 排版是空格对齐 → 转 markdown 表）
#   #71-75：data dictionary 英文段落（材料含 (1)~(5) 五个空）
LONG_GROUPS: dict[int, dict] = {
    69: {
        "title": "阅读以下材料，回答第 69-70 题",
        "gtype": "soft_passage",
        "blanks": {69: "69", 70: "70"},
        "lead": 69,
        "table": "jobs",
    },
    71: {
        "title": "阅读以下段落，回答第 71-75 题",
        "gtype": "reading",
        "blanks": {71: "1", 72: "2", 73: "3", 74: "4", 75: "5"},
        "lead": 71,
    },
}

# 作业表（PDF 里是空格对齐的文本 → 渲染成 markdown 表格才看得懂）
JOBS_TABLE_MD = """
表 1 习题用表

| 作业 | A | B | C | D | E | F | G | H |
|---|---|---|---|---|---|---|---|---|
| 紧前作业 | — | — | — | — | B | C | D，F | E，G |
| 所需天数 | 4 | 2 | 2 | 2 | 3 | 2 | 3 | 4 |
| 所需人数 | 8 | 2 | 6 | 4 | 6 | 7 | 2 | 1 |
"""

# ---------------------------------------------------------------- 章节模块
# PDF 题号 → 章节**中文名**（按内容判断，不沿用上游的英文 slug ——
# 上游把体系结构风格类题塞进 'other'、把嵌入式题塞进 'network'，是按抓取源分的，
# 不是按知识点分的）。
# 解析顺序：先按名字找模块；找不到 → 落到「历年真题」（ar_real）。
MODULE_OF_QUESTION: dict[int, str] = {
    1: "操作系统", 2: "计算机组成", 3: "软件工程", 4: "软件工程", 5: "新技术",
    6: "新技术", 7: "新技术", 8: "法律法规", 9: "数据结构", 10: "数据结构",
    11: "数据结构", 12: "数据结构", 13: "嵌入式技术", 14: "嵌入式技术",
    15: "软件工程", 16: "信息安全", 17: "软件工程", 18: "软件工程",
    19: "软件工程", 20: "软件工程", 21: "软件工程", 22: "软件工程",
    23: "软件工程", 24: "新技术", 25: "软件工程", 26: "软件工程",
    27: "软件工程", 28: "软件工程", 29: "软件工程", 30: "软件工程",
    31: "软件工程", 32: "软件工程", 33: "软件工程", 34: "软件工程",
    35: "操作系统", 36: "计算机组成", 37: "计算机组成", 38: "数据结构",
    39: "数据结构", 40: "信息安全", 41: "计算机组成", 42: "法律法规",
    43: "法律法规", 44: "软件工程", 45: "软件工程", 46: "软件工程",
    47: "软件工程", 48: "软件工程", 49: "软件工程", 50: "软件工程",
    51: "软件工程", 52: "新技术", 53: "软件工程", 54: "软件工程",
    55: "软件工程", 56: "软件工程", 57: "信息安全", 58: "信息安全",
    59: "软件工程", 60: "软件工程", 61: "软件工程", 62: "软件工程",
    63: "软件工程", 64: "软件工程", 65: "新技术", 66: "信息安全",
    67: "信息安全", 68: "数据结构", 69: "软件工程", 70: "软件工程",
    71: "英语", 72: "英语", 73: "英语", 74: "英语", 75: "英语",
}
# 同义名（库里叫法不同）
MODULE_ALIASES: dict[str, list[str]] = {
    "计算机组成": ["计算机基础", "计算机组成"],
    "数据库": ["数据库", "数据结构"],
    "法律法规": ["法律法规", "法律法规与知识产权"],
    "英语": ["英语", "专业英语"],
    "新技术": ["新技术", "新一代信息技术"],
}


# 空位标记：全角/半角括号 + 数字
_BLANK = re.compile(r"[（(]\s*(\d{1,2})\s*[）)]")
_EMPTY = "（ ）"
_NOASK = "（不作答）"


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("（", "(").replace("）", ")")
    t = re.sub(r"\s+", "", t)
    return t


def opts_fp(options: dict[str, str]) -> str:
    return "|".join(sorted(norm(v) for v in options.values() if v))


def db_options(q: Question) -> dict[str, str]:
    opts = q.options
    if isinstance(opts, list):
        return {str(o.get("key")): str(o.get("text", "")).strip() for o in opts if o.get("key")}
    if isinstance(opts, dict):
        return {str(k): str(v).strip() for k, v in opts.items()}
    return {}


def strip_blank_marker(text: str, label) -> str:
    """把题干里「（label）」换成「（ ）」。"""
    return re.sub(rf"[（(]\s*{re.escape(str(label))}\s*[）)]", _EMPTY, text, count=1)


def rewrite_blanks(stem: str, mine) -> str:
    """题干里的多个空：本题 → 「（ ）」，兄弟空 → 「（不作答）」。"""
    mine = str(mine)
    out: list[str] = []
    last = 0
    for m in _BLANK.finditer(stem):
        v = m.group(1)
        out.append(stem[last:m.start()])
        out.append(_EMPTY if v == mine else _NOASK)
        last = m.end()
    out.append(stem[last:])
    return "".join(out)


_CJK_END = re.compile(r"[一-鿿，。、；：！？）】』」]$")
_CJK_START = re.compile(r"^[一-鿿（【『「]")
_LATIN_END = re.compile(r"[A-Za-z0-9]$")
_LATIN_START = re.compile(r"^[A-Za-z0-9]")


def unwrap(text: str) -> str:
    """去掉 PDF 的**硬折行**（同一段被排版切成多行）。

    * 中文行内换行 → 直接接上（不留空格，中文里空格是脏的）；
    * 英文行内换行 → 用一个空格接上（单词不能粘连）；
    * 段落之间的空行 → 保留（段落是结构）。
    """
    lines = [ln.strip() for ln in (text or "").split("\n")]
    out: list[str] = []
    for ln in lines:
        if not ln:
            out.append("")
            continue
        if out and out[-1]:
            prev = out[-1]
            if _CJK_END.search(prev) and _CJK_START.match(ln):
                out[-1] = prev + ln
                continue
            if _LATIN_END.search(prev) and _LATIN_START.match(ln):
                out[-1] = prev + " " + ln
                continue
        out.append(ln)
    res: list[str] = []
    for ln in out:
        if not ln and res and not res[-1]:
            continue
        res.append(ln)
    return "\n".join(res).strip()


def normalize_blanks(text: str) -> str:
    """空位标记统一成「（N）」（PDF 里有「（ 2）」「（ 3 ）」这种带空格的）。"""
    t = re.sub(r"[（(]\s*(\d{1,2})\s*[）)]", r"（\1）", text)
    # 「（3） .」/「（3） ，」→ 空位括号后面紧跟的孤立标点，去掉中间的空格
    t = re.sub(r"（\d{1,2}）\s+([.,;:!?，。；：！？])", lambda m: m.group(0)[:m.group(0).index("）")+1] + m.group(1), t)
    return t


def fix_english_spacing(text: str) -> str:
    """修 PDF 抽英文段落时丢掉的空格（`life.The` / `,one` / `”in`）。"""
    t = re.sub(r",(?=[A-Za-z])", ", ", text)
    t = re.sub(r"\.(?=[A-Z])", ". ", t)
    t = re.sub(r"[)）](?=[A-Za-z])", lambda m: m.group(0) + " ", t)
    t = re.sub(r"[”\"](?=[A-Za-z])", lambda m: m.group(0) + " ", t)
    return t


def clean_material(text: str) -> str:
    """材料正文清理：去 PDF 硬折行 + 压掉多余空白行 + 空位标记归一。"""
    return normalize_blanks(unwrap(text))


# ---------------------------------------------------------------- DB 读取

def load_db(term: str, session=None):
    """读这一场的题 / 卷 / 模块。

    **必须传入落库用的那个 session** —— 否则 Question 对象是**游离态**
    （session 关闭后 detach），改它们的属性不会写进库（踩过一次：
    「校正 62 道」实际只落了新建的 13 道）。审计场景可以自己开 session。
    """
    def _load(s):
        subject = s.scalar(select(Subject).where(Subject.code == CODE))
        mods = s.scalars(select(Module).where(Module.subject_id == subject.id)).all()
        qs = s.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods]))
        ).all()
        papers = s.scalars(select(Paper).where(Paper.subject_id == subject.id)).all()
        by_no: dict[int, Question] = {}
        pat = re.compile(rf"{re.escape(term)}-(\d{{3}})$")
        for q in qs:
            m = pat.search(q.source_note or "")
            if m:
                by_no[int(m.group(1))] = q
        paper = next((p for p in papers if term in (p.name or "")), None)
        return by_no, paper, mods

    if session is not None:
        return _load(session)
    with SessionLocal() as s:
        return _load(s)


def find_section(session, paper_id: int) -> PaperSection | None:
    return session.scalar(
        select(PaperSection)
        .where(PaperSection.paper_id == paper_id)
        .order_by(PaperSection.sort)
    )


# ---------------------------------------------------------------- 匹配

def match(pdf_qs: list[dict], db_qs: dict[int, Question]) -> tuple[dict[int, int], list[int]]:
    """→ ({PDF题号: DB题号}, [没匹配上的 DB 题号])"""
    scores: dict[tuple[int, int], float] = {}
    for q in pdf_qs:
        fp = opts_fp(q["options"])
        for dno, dq in db_qs.items():
            if opts_fp(db_options(dq)) == fp:
                scores[(q["no"], dno)] = 1.0
                continue
            r = difflib.SequenceMatcher(
                None, norm(q["stem"]), norm(dq.stem or "")
            ).ratio()
            scores[(q["no"], dno)] = r * 0.9 if r >= 0.45 else 0.0
    pairs = sorted(
        ((s, p, d) for (p, d), s in scores.items() if s > 0),
        key=lambda x: (-x[0], x[1], x[2]),
    )
    taken_p: set[int] = set()
    taken_d: set[int] = set()
    assign: dict[int, int] = {}
    for _s, p, d in pairs:
        if p in taken_p or d in taken_d:
            continue
        assign[p] = d
        taken_p.add(p)
        taken_d.add(d)
    leftovers = sorted(d for d in db_qs if d not in taken_d)
    return assign, leftovers


# ---------------------------------------------------------------- 计划

def group_of_question(no: int) -> dict | None:
    for g in LONG_GROUPS.values():
        if no in g["blanks"]:
            return g
    return None


def build_plan(pdf_qs: list[dict], assign: dict[int, int] | None = None):
    """→ 每道 PDF 题的落库方案。"""
    plan = []
    for q in pdf_qs:
        no = q["no"]
        dbno = (assign or {}).get(no)
        g = group_of_question(no)
        if g is not None:
            label = g["blanks"][no]
            plan.append({
                "no": no,
                "db_no": dbno,
                "kind": "long_group",
                "label": label,
                "stem": f"阅读上面的材料，（{label}）处应填入（ ）。",
            })
            continue
        marks = q["blanks"]
        if len(marks) >= 2:
            # 本题的空 = 题号对应的那个标记（#18 的空是「（18）」，#19 是「（19）」）。
            # **不能取 min(marks)** —— 那会让 #18/#19 抢同一个空（实测两道题都把
            # 第一个空标成「（ ）」，学生看到的题面一模一样）。
            mine = no if no in marks else min(marks)
            plan.append({
                "no": no,
                "db_no": dbno,
                "kind": "multi_blank",
                "stem": rewrite_blanks(unwrap(q["stem"]), mine),
            })
            continue
        stem = unwrap(q["stem"])
        if marks:
            stem = strip_blank_marker(stem, min(marks))
        plan.append({"no": no, "db_no": dbno, "kind": "single", "stem": stem})
    return plan


def group_material(pdf_qs, g: dict) -> str:
    """题组材料：PDF 原文（清理折行）+ 表格转 markdown。

    pdf_qs 既可以是 list 也可以是 {题号: 题}。
    """
    if isinstance(pdf_qs, dict):
        lead = pdf_qs[g["lead"]]
    else:
        lead = next(q for q in pdf_qs if q["no"] == g["lead"])
    mat = clean_material(lead["stem"])
    if g.get("table") == "jobs":
        # 去掉 PDF 里空格对齐的表格原文，换成 markdown 表
        mat = re.sub(r"表 1 习题用表.*$", "", mat, flags=re.S).strip()
        mat = (mat + "\n\n" + JOBS_TABLE_MD.strip()).strip()
    else:
        # 英文段落：PDF 抽文本丢了词间空格（life.The / ,one / ”in）→ 补回来
        mat = fix_english_spacing(mat)
    return mat


# ---------------------------------------------------------------- 审计

def audit(args) -> int:
    data = parse_pdf(args.pdf)
    pdf_qs = data["questions"]
    db_qs, paper, mods = load_db(TERM)
    assign, leftovers = match(pdf_qs, db_qs)
    plan = build_plan(pdf_qs, assign)

    print(f"PDF 解析 {len(pdf_qs)} 题 / DB 该场 {len(db_qs)} 题")
    print(f"卷 {paper.id if paper else '—'}（{paper.name if paper else ''}）")
    print()
    print(f"{'PDF':>4} {'DB号':>5} {'DB id':>7} {'PDF答':>5} {'DB答':>5}  动作")
    print("-" * 100)
    n_fix = 0
    for q, pl in zip(pdf_qs, plan):
        no = q["no"]
        pa = q["answer"] or ""
        dbno = pl["db_no"]
        if dbno is None:
            print(f"{no:>4} {'—':>5} {'—':>7} {pa:>5} {'—':>5}  新建（PDF 有、DB 无）")
            n_fix += 1
            continue
        dq = db_qs[dbno]
        da = (dq.answer or "").strip()[:1].upper()
        acts = []
        if dbno != no:
            acts.append(f"题号 {dbno}→{no}")
        if pa and da != pa:
            acts.append(f"答案 {da}→{pa}")
        if acts:
            n_fix += 1
        print(
            f"{no:>4} {dbno:>5} {dq.id:>7} {pa:>5} {da:>5}  "
            f"{('、'.join(acts)) if acts else '一致'}"
        )
    print(f"\n--- DB 里 PDF 没有的题（上游重构题 / 别场题）{len(leftovers)} 道：")
    for d in leftovers:
        dq = db_qs[d]
        print(f"   id={dq.id} num={dq.number} ans={dq.answer!r} gid={dq.group_id} {norm(dq.stem or '')[:60]!r}")
    print(f"\n需处理 {n_fix} 处")
    return 0


# ---------------------------------------------------------------- 落库

def apply_fix(args) -> int:
    data = parse_pdf(args.pdf)
    pdf_qs = data["questions"]
    with SessionLocal() as s:
        db_qs, paper, mods = load_db(TERM, session=s)
        if paper is None:
            print("找不到这一期的卷")
            return 1
        sec = find_section(s, paper.id)
        if sec is None:
            print("找不到分区")
            return 1
        assign, leftovers = match(pdf_qs, db_qs)
        plan = build_plan(pdf_qs, assign)

        real_mod = next((m for m in mods if m.code == "ar_real"), mods[0])
        mod_by_name = {m.name: m for m in mods}

        def mod_for(no: int) -> Module:
            name = MODULE_OF_QUESTION.get(no)
            if not name:
                return real_mod
            for cand in MODULE_ALIASES.get(name, [name]):
                if cand in mod_by_name:
                    return mod_by_name[cand]
            return real_mod

        # ---- 1) 删掉上游重构题（连同卷内条目、考点关联、题组）
        #   **必须逐条 s.delete(obj)** —— 批量 delete(synchronize_session=False)
        #   之后 identity map 里还留着那些对象，flush 时会发出 UPDATE →
        #   StaleDataError（expected 1 row, 0 matched）。
        del_qids = [db_qs[d].id for d in leftovers]
        if del_qids:
            s.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(del_qids)))
            s.execute(delete(question_knowledge_point).where(
                question_knowledge_point.c.question_id.in_(del_qids)))
            for d in leftovers:
                s.delete(db_qs[d])
            s.flush()
            gids = list({db_qs[d].group_id for d in leftovers if db_qs[d].group_id})
            for gid in gids:
                left = s.scalar(
                    select(Question.id).where(Question.group_id == gid).limit(1)
                )
                if left is None:
                    grp = s.get(QuestionGroup, gid)
                    if grp is not None:
                        s.delete(grp)
            s.flush()
            print(f"删除上游重构题 {len(del_qids)} 道")

        # ---- 2) 共享材料：建题组（每个材料段一个组）
        group_of: dict[int, QuestionGroup] = {}
        for lead_no, g in LONG_GROUPS.items():
            title = g["title"]
            old = s.scalars(
                select(QuestionGroup).where(QuestionGroup.title == title)
            ).all()
            for og in old:
                og_qs = list(
                    s.scalars(select(Question).where(Question.group_id == og.id)).all()
                )
                if og_qs:
                    og_qids = [q.id for q in og_qs]
                    s.execute(
                        delete(PaperQuestion).where(PaperQuestion.question_id.in_(og_qids))
                    )
                    s.execute(
                        delete(question_knowledge_point).where(
                            question_knowledge_point.c.question_id.in_(og_qids)
                        )
                    )
                    for oq in og_qs:
                        s.delete(oq)
                s.delete(og)
            s.flush()
            mat = group_material(pdf_qs, g)
            grp = QuestionGroup(
                module_id=real_mod.id,
                year=2024,
                title=title,
                material=mat,
                material_format="md" if g.get("table") else "text",
                extra={"gtype": g["gtype"], "soft_module": "shared_passage"},
            )
            s.add(grp)
            s.flush()
            for no in g["blanks"]:
                group_of[no] = grp
            print(f"题组「{title}」已建（{len(g['blanks'])} 道子题，材料 {len(mat)} 字）")

        # ---- 3) 逐题校正
        changed = created = 0
        for q, pl in zip(pdf_qs, plan):
            no = q["no"]
            dbno = pl["db_no"]
            opts = [{"key": k, "text": v} for k, v in sorted(q["options"].items())]
            src = f"ruankao:{CODE}:real-{TERM}-{no:03d}"
            if dbno is None:
                row = Question(
                    module_id=mod_for(no).id,
                    qtype="single_choice",
                    number=no,
                    stem=pl.get("stem") or "",
                    group_id=(group_of[no].id if pl["kind"] == "long_group" else None),
                    options=opts,
                    answer=q["answer"],
                    analysis=(q["analysis"] or "").strip() or None,
                    year=2024,
                    score=1.0,
                    source_note=src,
                    raw={
                        "term": TERM,
                        "module": "pdf_corrected",
                        "knowledge": "",
                        "source_type": "real",
                        "source_file": args.pdf_source,
                    },
                )
                s.add(row)
                s.flush()
                created += 1
                continue
            row = db_qs[dbno]
            row.source_note = src
            row.number = no
            row.module_id = mod_for(no).id
            row.options = opts
            if q["answer"]:
                row.answer = q["answer"]
            if q["analysis"]:
                row.analysis = q["analysis"].strip()
            if pl["kind"] == "long_group":
                row.stem = pl["stem"]
                row.group_id = group_of[no].id
            else:
                row.stem = pl["stem"]
                row.group_id = None
            raw = dict(row.raw or {})
            raw["source_file"] = args.pdf_source
            raw["pdf_corrected"] = True
            row.raw = raw
            changed += 1

        # ---- 4) 重排卷内顺序
        s.flush()
        rows = s.scalars(
            select(PaperQuestion).where(PaperQuestion.section_id == sec.id)
        ).all()
        by_qid = {r.question_id: r for r in rows}
        for q in s.scalars(
            select(Question).where(
                Question.source_note.like(f"ruankao:{CODE}:real-{TERM}-%")
            )
        ).all():
            r = by_qid.get(q.id)
            if r is None:
                s.add(PaperQuestion(section_id=sec.id, question_id=q.id, sort=q.number or 0))
            else:
                r.sort = q.number or 0
                r.group_id = q.group_id
        s.flush()
        print(f"卷内顺序已重排（{sec.id}）")

        s.commit()
        print(f"\n校正 {changed} 道，新建 {created} 道，删除 {len(del_qids)} 道")

    if args.sync_sources:
        sync_sources(args)
    return 0


# ---------------------------------------------------------------- 同步源

def sync_sources(args) -> None:
    """把校正结果写回 fixture 与本地题库。"""
    data = parse_pdf(args.pdf)
    pdf_qs = {q["no"]: q for q in data["questions"]}
    plan = build_plan(data["questions"])

    def patch(entry: dict) -> None:
        no = entry.get("questionNo")
        pq = pdf_qs.get(no)
        if pq is None:
            return
        pl = plan[no - 1]
        entry["options"] = {k: v for k, v in sorted(pq["options"].items())}
        entry["answer"] = pq["answer"]
        entry["analysis"] = (pq["analysis"] or "").strip() or "（解析待补充）"
        entry["questionNo"] = no
        entry["id"] = f"real-{TERM}-{no:03d}"
        g = group_of_question(no)
        if g is not None:
            # 共享材料：题干只留指向，材料放 passage 字段（导入器据此建题组）
            entry["stem"] = pl["stem"]
            entry["passage"] = {
                "title": g["title"],
                "gtype": g["gtype"],
                "material": group_material(pdf_qs, g),
                "format": "md" if g.get("table") else "text",
                "blanks": g["blanks"],
            }
        else:
            entry["stem"] = pl["stem"]
            entry.pop("passage", None)

    for path in (
        Path(__file__).resolve().parent / "fixtures" / f"ruankao_{CODE}.json",
        ROOT / "data" / "raw" / "ruankao" / "data" / "bank.json",
    ):
        if not path.exists():
            print(f"跳过（不存在）：{path}")
            continue
        data2 = json.loads(path.read_text(encoding="utf-8"))
        n = 0
        for c in data2.get("choices") or []:
            if c.get("term") != TERM:
                continue
            patch(c)
            n += 1
        path.write_text(json.dumps(data2, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已更新：{path}（{n} 条）")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--pdf-source", default="环球网校第三方 PDF")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--sync-sources", action="store_true", help="同时写回 fixture 与本地题库")
    args = ap.parse_args()
    if args.apply:
        sys.exit(apply_fix(args))
    sys.exit(audit(args))


if __name__ == "__main__":
    main()
