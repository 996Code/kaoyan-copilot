"""按**内容**把权威 PDF 的题与 DB 现有题一一对齐（审计用，不改库）。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
架构师 2024 上半年这一场的 DB 题是两个上游按「同一题号」合并的结果
（awesome 的重构题 + hongge 的另一套题号互相顶掉），题号整体错位。

**对齐判据（按强度排序）**
  1. **选项集合完全一致**（归一化后排序比较）→ 最强证据；
  2. **题干相似度**（difflib）≥ 阈值。

只靠题干不够：上游把部分题干**压缩改写**过（如 PDF「物联网是指通过信息传感设备…」
在库里是「物联网应用一般分为三层，分别为()」），所以选项集合才是主判据。

用法（backend 目录）：
    .venv/bin/python -I scripts/align_arch_2024h1.py --pdf /tmp/arch2024h1.txt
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


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("（", "(").replace("）", ")")
    t = re.sub(r"\s+", "", t)
    return t


def opts_fp(options: dict[str, str]) -> str:
    """选项集合指纹（排序后拼接）—— 上游改写题干时选项一般不动。"""
    return "|".join(sorted(norm(v) for v in options.values() if v))


def db_options(q: Question) -> dict[str, str]:
    opts = q.options
    if isinstance(opts, list):
        return {str(o.get("key")): str(o.get("text", "")).strip() for o in opts if o.get("key")}
    if isinstance(opts, dict):
        return {str(k): str(v).strip() for k, v in opts.items()}
    return {}


def load_db(code: str, term: str):
    with SessionLocal() as s:
        subject = s.scalar(select(Subject).where(Subject.code == code))
        mods = s.scalars(select(Module).where(Module.subject_id == subject.id)).all()
        qs = s.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods]))
        ).all()
        papers = s.scalars(select(Paper).where(Paper.subject_id == subject.id)).all()
        by_term = {}
        for p in papers:
            by_term.setdefault(f"{p.year}", []).append(p)
    out = {}
    for q in qs:
        m = re.search(rf"{re.escape(term)}-(\d{{3}})$", q.source_note or "")
        if m:
            out[int(m.group(1))] = q
    return out


def find_paper(code: str, term: str):
    """找到这一期的「综合知识」卷 + 分区 + 卷内顺序。"""
    year = int(re.search(r"(\d{4})", term).group(1))
    with SessionLocal() as s:
        subject = s.scalar(select(Subject).where(Subject.code == code))
        papers = s.scalars(select(Paper).where(Paper.subject_id == subject.id, Paper.year == year)).all()
        for p in papers:
            if term in (p.name or ""):
                secs = s.scalars(
                    select(PaperSection).where(PaperSection.paper_id == p.id).order_by(PaperSection.sort)
                ).all()
                sec = secs[0] if secs else None
                items = []
                if sec is not None:
                    for it in s.scalars(
                        select(PaperQuestion)
                        .where(PaperQuestion.section_id == sec.id)
                        .order_by(PaperQuestion.sort)
                    ).all():
                        items.append((it.sort, it.question_id, it.group_id))
                return p, sec, items
    return None, None, []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default="/tmp/arch2024h1.txt")
    ap.add_argument("--code", default="architect")
    ap.add_argument("--term", default=TERM)
    args = ap.parse_args()

    data = parse_pdf(args.pdf)
    pdf_qs = data["questions"]
    db_qs = load_db(args.code, args.term)
    paper, sec, items = find_paper(args.code, args.term)

    print(f"PDF {len(pdf_qs)} 题 / DB {len(db_qs)} 题 / 卷 {paper.id if paper else '—'} 分区 {sec.id if sec else '—'} 共 {len(items)} 个卷内条目")
    print()

    used: set[int] = set()
    rows = []
    for q in pdf_qs:
        fp = opts_fp(q["options"])
        hit = None
        why = ""
        for dno, dq in sorted(db_qs.items()):
            if dq.id in used:
                continue
            if opts_fp(db_options(dq)) == fp:
                hit, why = dq, "opts"
                break
        if hit is None:
            best, best_r = None, 0.0
            for dno, dq in sorted(db_qs.items()):
                if dq.id in used:
                    continue
                r = difflib.SequenceMatcher(None, norm(q["stem"]), norm(dq.stem or "")).ratio()
                if r > best_r:
                    best, best_r = dq, r
            if best_r >= 0.5:
                hit, why = best, f"stem{best_r:.2f}"
        if hit is not None:
            used.add(hit.id)
        rows.append((q, hit, why))

    print(f"{'PDF':>4} {'DB号':>5} {'DB id':>7} {'依据':<9} {'PDF答':>5} {'DB答':>5}  说明")
    print("-" * 118)
    bad = 0
    for q, dq, why in rows:
        no = q["no"]
        pa = q["answer"] or ""
        if dq is None:
            print(f"{no:>4} {'—':>5} {'—':>7} {'缺':<9} {pa:>5} {'—':>5}  {norm(q['stem'])[:52]}")
            bad += 1
            continue
        da = (dq.answer or "").strip()[:1].upper()
        notes = []
        if dq.number != no:
            notes.append(f"题号错位→{dq.number}")
        if pa and da and pa != da:
            notes.append(f"答案 {da}→{pa}")
        if notes:
            bad += 1
        print(
            f"{no:>4} {dq.number:>5} {dq.id:>7} {why:<9} {pa:>5} {da:>5}  "
            f"{norm(q['stem'])[:44]}{('  ← ' + ', '.join(notes)) if notes else ''}"
        )
    leftover = [dq for dno, dq in sorted(db_qs.items()) if dq.id not in used]
    print(f"\n--- DB 里 PDF 没有的题 {len(leftover)} 道（上游重构题 / 别场题）：")
    for dq in leftover:
        print(f"   id={dq.id} num={dq.number} ans={dq.answer!r} gid={dq.group_id} {norm(dq.stem or '')[:60]!r}")
    print(f"\n需处理 {bad} 处")


if __name__ == "__main__":
    main()
