"""修高项「一题多空」题：题干里只保留本题要答的那一空。

背景（2026-12-17）
------------------
软考综合知识里有一类**一题多空**（数字题）的题：一道原卷大题里含 2~3 个空，
原卷在共享题干里用「（33）」「（34）」标出每道子题的空位，题库把它拆成多条
Question，每条只考一个空。

上游题库对「本题考哪个空」的标注五花八门（题号 /「答此空」/「请作答此空」/
「此空作答」…），题干里**同时留着兄弟题的空** → 学生不知道该填哪个
→ 整道题不可用。

本脚本：
  1. 扫出所有高项**单选题**里含 ≥1 个空位的题；
  2. 用 `app.core.gaoxiang_multiblank.normalize_multiblank` 归组、定归属、
     改写题干（本题要答的空 → 「（ ）」；其它空 → 「（不作答）」）；
  3. 单空题顺手把「（请作答此空）」「（33）」这类标记洗成「（ ）」；
  4. 写回 DB，并**清掉引用这些题的模考记录**（题目换代 → 旧记录失效）。

脚本**幂等**：已改写过的题靠「唯一的空括号」这条痕迹认出自己答的是哪一空，
再跑不会把「（不作答）」又当成兄弟题的空。

用法（backend 目录）：
  .venv/bin/python -I scripts/fix_gaoxiang_multiblank.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.gaoxiang_multiblank import (  # noqa: E402
    normalize_multiblank,
    parse_blanks,
)
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

TRACK = "gaoxiang"
# 软考高级资格有**五个**科目（高项 / 分析师 / 架构师 / 网规师 / 规管师），
# 它们都是「综合知识 75 题单选」结构，一题多空的问题一样存在。
# 旧版本只跑 gaoxiang 一个科目 → 分析师/架构师/网规师的三科**从没被处理过**
# （实测三科共 287 道多空题题干仍带着兄弟题的空 → 学生不知道该填哪个）。
SUBJECT_CODES = ("gaoxiang", "analyst", "architect", "network", "planner")


def _vol_map(session, subject_id: int) -> tuple[dict[int, str], dict[int, int]]:
    """题目 → 所在真题卷（期次）/ 卷内序号。章节练习题没有卷 → 不出现。

    按**科目**过滤（软考各资格期次名重合，只按 source='ruankao' 会串科）。
    """
    vols: dict[int, str] = {}
    seqs: dict[int, int] = {}
    rows = session.execute(
        select(PaperQuestion.question_id, PaperQuestion.sort, Paper.name)
        .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
        .join(Paper, Paper.id == PaperSection.paper_id)
        .where(Paper.subject_id == subject_id, Paper.source == "ruankao")
    ).all()
    for qid, sort, name in rows:
        vol = (name or "").replace(" 综合知识", "").strip()
        if qid not in vols:
            vols[qid] = vol
            seqs[qid] = sort
    return vols, seqs


def _process_subject(session, code: str) -> list[tuple[Question, str]]:
    """处理一个科目，返回「(题目, 新题干)」清单。"""
    subject = session.scalar(select(Subject).where(Subject.code == code))
    if subject is None:
        print(f"[{code}] 科目不存在，跳过")
        return []
    mod_ids = [
        m.id
        for m in session.scalars(select(Module).where(Module.subject_id == subject.id)).all()
    ]
    rows = session.scalars(
        select(Question).where(
            Question.module_id.in_(mod_ids),
            Question.qtype == "single_choice",
        )
    ).all()

    targets: list[Question] = []
    for q in rows:
        _text, blanks = parse_blanks(q.stem or "")
        if blanks:
            targets.append(q)
    print(f"[{code}] {subject.name}：单选题 {len(rows)} 道，含空位 {len(targets)} 道")

    vol, seq = _vol_map(session, subject.id)
    items = []
    for q in targets:
        opts = {o.get("key"): (o.get("text") or "") for o in (q.options or [])}
        ans = q.answer
        if isinstance(ans, list):
            ans = "".join(ans)
        items.append({
            "id": q.id,
            "stem": q.stem or "",
            "options": opts,
            "answer": (ans or "").strip(),
            "analysis": q.analysis or "",
            "vol": vol.get(q.id, ""),
            "no": q.number,
            "seq": seq.get(q.id),
        })

    out = normalize_multiblank(items)
    by_id = {it["id"]: it for it in out}

    changed: list[tuple[Question, str]] = []
    touched: set[int] = set()
    for q in targets:
        new_stem = by_id[q.id].get("stem")
        if new_stem and new_stem != q.stem:
            changed.append((q, new_stem))
            touched.add(q.id)

    # 单空题：把「（请作答此空）」「（33）」洗成「（ ）」
    for q in targets:
        if q.id in touched:
            continue
        text, blanks = parse_blanks(q.stem or "")
        if len(blanks) != 1:
            continue
        b = blanks[0]
        if b.kind in ("ask", "num", "noask"):
            new_stem = text[:b.start] + "（ ）" + text[b.end:]
            if new_stem != q.stem:
                changed.append((q, new_stem))
                touched.add(q.id)

    print(f"  → 需要改写题干：{len(changed)} 道")
    return changed


def main(dry: bool) -> None:
    with SessionLocal() as session:
        changed: list[tuple[Question, str]] = []
        for code in SUBJECT_CODES:
            changed.extend(_process_subject(session, code))

        print(f"\n合计需要改写题干：{len(changed)} 道")
        for q, new_stem in changed[:40]:
            print(f"  id={q.id} no={q.number}")
            print(f"    旧: {q.stem[:120]}")
            print(f"    新: {new_stem[:120]}")
        if len(changed) > 40:
            print(f"  …（其余 {len(changed) - 40} 道略）")

        if dry:
            print("（dry-run，未写库）")
            return

        for q, new_stem in changed:
            q.stem = new_stem
        session.commit()
        print(f"已写库 {len(changed)} 道")

        ids = [q.id for q, _ in changed]
        if ids:
            n = purge_exam_records_for_questions(session, ids)
            session.commit()
            print(f"清理模考记录 {n} 条")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
