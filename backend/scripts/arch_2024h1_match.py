"""PDF ↔ DB 内容对齐（架构师 2024 上半年），输出**全局最优**的一一对应关系。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
DB 里这一场的题号整体错位（上游两个源按同一题号互相顶掉），本题号是
**按内容**重新对齐的唯一依据。

判据（按强度）：
  1. **选项集合一致**（归一化后排序比较）—— 上游改写题干时选项一般不动；
  2. **题干相似度**（difflib 归一化后）≥ 0.45；
  3. **人工兜底**（MANUAL）—— 中英同题、PDF 缺题等情况。

用法（backend 目录）：
    .venv/bin/python -I scripts/arch_2024h1_match.py --pdf /tmp/arch2024h1.txt
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Module, Paper, PaperQuestion, PaperSection, Question, Subject  # noqa: E402
from scripts.arch_pdf import parse_pdf  # noqa: E402

TERM = "2024年上半年"

# 人工兜底：PDF 题号 → DB 题号（内容判据失灵时）
#   PDF#1 是「先来先服务调度算法」，DB 里是**英文**版（awesome 源的翻译），
#   选项文本不同、题干语言不同 → 内容判据匹配不上。
MANUAL: dict[int, int] = {1: 4}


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


def load_db(code: str, term: str) -> dict[int, Question]:
    with SessionLocal() as s:
        subject = s.scalar(select(Subject).where(Subject.code == code))
        mods = s.scalars(select(Module).where(Module.subject_id == subject.id)).all()
        qs = s.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods]))
        ).all()
    out: dict[int, Question] = {}
    pat = re.compile(rf"{re.escape(term)}-(\d{{3}})$")
    for q in qs:
        m = pat.search(q.source_note or "")
        if m:
            out[int(m.group(1))] = q
    return out


def similarity(pdf_stem: str, db_stem: str) -> float:
    return difflib.SequenceMatcher(None, norm(pdf_stem), norm(db_stem)).ratio()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default="/tmp/arch2024h1.txt")
    ap.add_argument("--code", default="architect")
    ap.add_argument("--term", default=TERM)
    args = ap.parse_args()

    data = parse_pdf(args.pdf)
    pdf_qs = data["questions"]
    db_qs = load_db(args.code, args.term)

    # ---- 1) 候选打分矩阵
    db_nos = sorted(db_qs)
    pdf_nos = [q["no"] for q in pdf_qs]
    scores: dict[tuple[int, int], float] = {}
    for q in pdf_qs:
        fp = opts_fp(q["options"])
        for dno in db_nos:
            dq = db_qs[dno]
            s = 0.0
            if opts_fp(db_options(dq)) == fp:
                s = 1.0
            else:
                r = similarity(q["stem"], dq.stem or "")
                s = r * 0.9 if r >= 0.45 else 0.0
            scores[(q["no"], dno)] = s

    # ---- 2) 贪心分配（分数从高到低），保证一一对应
    pairs = sorted(
        ((s, p, d) for (p, d), s in scores.items() if s > 0),
        key=lambda x: (-x[0], x[1], x[2]),
    )
    taken_p: set[int] = set()
    taken_d: set[int] = set()
    assign: dict[int, int] = {}
    for s, p, d in pairs:
        if p in taken_p or d in taken_d:
            continue
        assign[p] = d
        taken_p.add(p)
        taken_d.add(d)

    # ---- 3) 人工兜底
    for p, d in MANUAL.items():
        if p in assign and assign[p] != d and d not in taken_d - {assign[p]}:
            taken_d.discard(assign[p])
            taken_p.discard(p)
            assign[p] = d
            taken_d.add(d)
            taken_p.add(p)

    print(f"PDF {len(pdf_qs)} 题 / DB {len(db_qs)} 题；匹配上 {len(assign)} 题")
    print(f"\n{'PDF':>4} {'DB号':>5} {'DB id':>7} {'分':>5} {'PDF答':>5} {'DB答':>5}  说明")
    print("-" * 116)
    unmatched_pdf = []
    for q in pdf_qs:
        no = q["no"]
        pa = q["answer"] or ""
        dno = assign.get(no)
        if dno is None:
            unmatched_pdf.append(no)
            print(f"{no:>4} {'—':>5} {'—':>7} {'—':>5} {pa:>5} {'—':>5}  ** PDF 有、DB 无（需新建）")
            continue
        dq = db_qs[dno]
        da = (dq.answer or "").strip()[:1].upper()
        notes = []
        if da != pa:
            notes.append(f"答案 {da}→{pa}")
        if dno != no:
            notes.append(f"号 {dno}→{no}")
        print(
            f"{no:>4} {dno:>5} {dq.id:>7} {scores[(no, dno)]:>5.2f} {pa:>5} {da:>5}  "
            f"{norm(q['stem'])[:40]}{('  ← ' + ', '.join(notes)) if notes else ''}"
        )
    unmatched_db = [d for d in db_nos if d not in taken_d]
    print(f"\nPDF 无对应（需新建）{len(unmatched_pdf)} 道：{unmatched_pdf}")
    print(f"DB 无对应（上游重构题，需删）{len(unmatched_db)} 道：{unmatched_db}")
    for d in unmatched_db:
        dq = db_qs[d]
        print(f"   id={dq.id} num={dq.number} ans={dq.answer!r} gid={dq.group_id} {norm(dq.stem or '')[:64]!r}")

    print("\n=== 逐题：DB 题干 vs PDF 题干（看要不要沿用 DB 的题干）===")
    for q in pdf_qs:
        dno = assign.get(q["no"])
        if dno is None:
            continue
        dq = db_qs[dno]
        same = norm(q["stem"])[:40] == norm(dq.stem or "")[:40]
        if not same:
            print(f"\n[{q['no']}] PDF: {norm(q['stem'])[:120]}")
            print(f"      DB : {norm(dq.stem or '')[:120]}")


if __name__ == "__main__":
    main()
