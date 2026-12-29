"""把 DB 里某场真题，与**权威 PDF**做**顺序对齐**（不改库，只做审计）。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
架构师 2024 上半年这一场，DB 里的题是**两个上游按「同一题号」合并**的结果：

  * awesome-ruankao：#63-67 与 #68-75 是**上游自己重构的题**（它在
    「数据来源表」里写着「第63-67题 …知识点重构」「第68-75题 …历年英语题型模式
    重构，⭐⭐⭐（英文段落为重构版）」）；
  * hongge：#66 起是**另一套题号**（#66 知识产权 / #70 乳制品 / #71-75 另一篇
    英文段落 data dictionary）。

合并键是 `(term, questionNo)` → **同号覆盖** → 两边同号互相顶掉。

**权威依据**：环球网校第三方试卷 PDF（含「选择题解析」与参考答案）。它的题号
与 hongge 一致、与 awesome 的重构版不一致 → 说明 awesome 那 8 道英文段落
**不属于这一场真题**。

**这个脚本做什么**
把 PDF 的题干序列与 DB 的题干序列做**序列对齐**（difflib），输出：
  * DB 题号 → PDF 真实题号 的映射；
  * DB 有而 PDF 没有（= 上游重构 / 别的场的题）；
  * PDF 有而 DB 没有（= 真题缺失）。

用法（backend 目录）：
    pdftotext -layout <试卷>.pdf <试卷>.txt
    .venv/bin/python -I scripts/align_pdf_question_numbers.py --pdf <试卷>.txt
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

# ---------------------------------------------------------------- PDF 解析

_ANALYSIS_HEAD = re.compile(r"^\s*((?:（\d+）\s*)+)\s*试题分析")
_OPT_INLINE = re.compile(r"(?:^|\s)([A-D])\s*[.．、]\s*([^（(]*?)(?=\s+[A-D]\s*[.．、]|$)")
_Q_MARK = re.compile(r"[（(]\s*(\d{1,2})\s*[）)]")
_BULLET = re.compile(r"[●•]")


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("（", "(").replace("）", ")")
    t = re.sub(r"\s+", "", t)
    return t


def _clean(text: str) -> str:
    t = text or ""
    t = re.sub(r"学员专用\s*请勿外泄", " ", t)
    t = re.sub(r"关注公众号[^ ]*", " ", t)
    t = re.sub(r"系统架构设计师\s*\d+", " ", t)
    return t


def split_exam_and_analysis(text: str) -> tuple[str, str]:
    m = re.search(r"选择题解析", text)
    if not m:
        return text, ""
    return text[: m.start()], text[m.start():]


def parse_exam_questions(exam_text: str) -> dict[int, dict]:
    """试卷正文 → {题号: {'stem':…, 'options': {A:…}}}（按 ● 切题块）。"""
    lines = _clean(exam_text).split("\n")
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in lines:
        if _BULLET.search(ln):
            if cur:
                blocks.append(cur)
            cur = [_BULLET.split(ln)[-1]]
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)

    out: dict[int, dict] = {}
    for blk in blocks:
        raw = "\n".join(blk)
        marks = _Q_MARK.findall(raw)
        if not marks:
            continue
        no = int(marks[0])
        head, _, tail = raw.partition(_Q_MARK.search(raw).group(0))
        stem = head.strip()
        opts: dict[str, str] = {}
        for ln in tail.split("\n"):
            if _Q_MARK.search(ln) and opts:
                break
            for m in _OPT_INLINE.finditer(ln):
                val = m.group(2).strip()
                if val:
                    opts[m.group(1)] = val
        out[no] = {"stem": stem, "options": opts, "raw": raw}
    return out


def parse_answer_key(analysis_text: str) -> dict[int, str]:
    lines = analysis_text.split("\n")
    heads = []
    for i, ln in enumerate(lines):
        m = _ANALYSIS_HEAD.match(ln)
        if m:
            heads.append((i, [int(x) for x in re.findall(r"（(\d+)）", m.group(1))]))
    ans: dict[int, str] = {}
    for idx, (i, nums) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        body = "\n".join(lines[i:end])
        m = re.search(r"参考答案[：:]\s*([A-D])", body)
        if m:
            for n in nums:
                ans[n] = m.group(1)
    return ans


# ---------------------------------------------------------------- DB 读取


def load_db_questions(code: str, term: str) -> dict[int, Question]:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == code))
        if subject is None:
            return {}
        mods = session.scalars(select(Module).where(Module.subject_id == subject.id)).all()
        if not mods:
            return {}
        qs = session.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods]))
        ).all()
    by_no: dict[int, Question] = {}
    pat = re.compile(rf"{re.escape(term)}-(\d{{3}})$")
    for q in qs:
        m = pat.search(q.source_note or "")
        if m:
            by_no[int(m.group(1))] = q
    return by_no


def db_options(q: Question) -> dict[str, str]:
    opts = q.options
    if isinstance(opts, list):
        return {str(o.get("key")): str(o.get("text", "")).strip() for o in opts if o.get("key")}
    if isinstance(opts, dict):
        return {str(k): str(v).strip() for k, v in opts.items()}
    return {}


# ---------------------------------------------------------------- 顺序对齐


def _pdf_key(p: dict) -> str:
    """PDF 题目的可比指纹：题干 + 选项集合。"""
    opts = "".join(sorted(_norm(v) for v in p.get("options", {}).values()))
    return _norm(p.get("stem", "")) + "|" + opts


def _db_key(q: Question) -> str:
    opts = "".join(sorted(_norm(v) for v in db_options(q).values()))
    return _norm(q.stem or "") + "|" + opts


def sequence_align(pdf_keys: list[tuple[int, str]], db_keys: list[tuple[int, str]]) -> list[tuple]:
    """序列对齐 → [(db_no, pdf_no, tag)]；tag ∈ {'=' 同位, 'replace' 替换, 'delete' DB 多, 'insert' PDF 多}"""
    a = [k for _, k in pdf_keys]
    b = [k for _, k in db_keys]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for off in range(i2 - i1):
                out.append((db_keys[j1 + off][0], pdf_keys[i1 + off][0], "="))
        elif tag == "replace":
            for off in range(max(i2 - i1, j2 - j1)):
                pno = pdf_keys[i1 + off][0] if i1 + off < i2 else None
                dno = db_keys[j1 + off][0] if j1 + off < j2 else None
                out.append((dno, pno, "replace"))
        elif tag == "delete":  # PDF 有、DB 没有
            for off in range(i2 - i1):
                out.append((None, pdf_keys[i1 + off][0], "insert"))
        elif tag == "insert":  # DB 有、PDF 没有
            for off in range(j2 - j1):
                out.append((db_keys[j1 + off][0], None, "delete"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--code", default="architect")
    ap.add_argument("--term", default="2024年上半年")
    ap.add_argument("--dump-pdf", action="store_true", help="打印 PDF 解析结果")
    args = ap.parse_args()

    text = Path(args.pdf).read_text(encoding="utf-8")
    exam, analysis = split_exam_and_analysis(text)
    pdf_qs = parse_exam_questions(exam)
    pdf_ans = parse_answer_key(analysis)
    db_qs = load_db_questions(args.code, args.term)
    print(f"PDF 解析出 {len(pdf_qs)} 题、{len(pdf_ans)} 条答案；DB 该场 {len(db_qs)} 题")

    if args.dump_pdf:
        print("\n=== PDF 题号 → 题干 ===")
        for no in sorted(pdf_qs):
            p = pdf_qs[no]
            opts = " ".join(f"{k}.{v}" for k, v in sorted(p.get("options", {}).items()))
            print(f"[{no:>3}] ans={pdf_ans.get(no, '—')} {p['stem'][:52]!r}")
            print(f"       {opts[:150]}")
        print()

    pdf_keys = [(no, _pdf_key(pdf_qs[no])) for no in sorted(pdf_qs)]
    db_keys = [(no, _db_key(db_qs[no])) for no in sorted(db_qs)]
    ops = sequence_align(pdf_keys, db_keys)

    print(f"{'DB':>4} → {'PDF':>4}  {'对齐':<8} {'DB答案':>6} {'PDF答案':>7}  题干")
    print("-" * 118)
    problems = []
    for dno, pno, tag in ops:
        if dno is None:
            p = pdf_qs.get(pno, {})
            print(f"{'—':>4} → {pno:>4}  {'PDF缺':<8} {'':>6} {pdf_ans.get(pno, '—'):>7}  {p.get('stem', '')[:46]}")
            problems.append((dno, pno, tag))
            continue
        if pno is None:
            q = db_qs[dno]
            print(f"{dno:>4} → {'—':>4}  {'DB多余':<8} {(q.answer or '—')[:1]:>6} {'—':>7}  {(q.stem or '')[:46]}")
            problems.append((dno, pno, tag))
            continue
        q = db_qs[dno]
        db_ans = (q.answer or "").strip()[:1].upper()
        pa = pdf_ans.get(pno)
        notes = []
        if dno != pno:
            notes.append("题号错位")
        if pa and db_ans and pa != db_ans:
            notes.append("答案不一致")
        mark = ",".join(notes)
        print(
            f"{dno:>4} → {pno:>4}  {tag:<8} {db_ans:>6} {str(pa or '—'):>7}  "
            f"{(q.stem or '')[:40]}{('  ← ' + mark) if mark else ''}"
        )
        if mark:
            problems.append((dno, pno, tag))
    print(f"\n需处理 {len(problems)} 处")


if __name__ == "__main__":
    main()
