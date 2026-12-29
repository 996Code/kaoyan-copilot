"""高项「论文」卷重建：按 fixture 重排题面（去泄题）+ 建/补期次卷。

背景（2026-12-17）：
  * 上游 `build_subject_banks.mjs` 解析 md 论文时，把节内的「写作要点/写作思路」
    整段塞进了 prompt → 题干里直接印着采分点（13 道论文泄题）；
  * 2026 年上半年两个批次的论文根本没进库（上游解析器显式跳过 2026 的 md）；
  * 论文卷的候选语义（N 选 1，每道 75 分）由 fix_gaoxiang_choice_papers.py 负责。

口径来源：`scripts/fixtures/itpm_essays.json`（由 build_gaoxiang_essay_fixture.py
从 md 原文 + 结构化题库生成，随 git 走）。

本脚本（幂等，带 --dry）：
  1. 清掉旧的论文题与卷内挂接；
  2. 每道论文 = 一条 Question（stem = 题面，不含答案；answer = 写作要点；
     分值 75 分）；
  3. 期次没有卷就建卷（含 2026 年上半年两个批次）；
  4. 候选数 > 1 → 分区写 choose_count = 1（考生挑 1 道练）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_essay_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_paper,
    purge_exam_records_for_questions,
)
from app.core.rubric_store import attach_rubric  # noqa: E402
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_essays.json"

TRACK = "gaoxiang"
BLOCK = "论文"          # 卷名 / 分区名
MODULE_NAME = "论文写作"  # 模块名（库的模块叫「论文写作」，卷叫「论文」")
UNIT_SCORE = 75.0
BLOCK_TOTAL = 75.0
CHOOSE = 1


def _year_of(term: str) -> int | None:
    digits = "".join(ch for ch in term if ch.isdigit())
    return int(digits[:4]) if len(digits) >= 4 else None


def rebuild_term(session, subject: Subject, essay_mod: Module, term: str, essays: list[dict]):
    """重建某期次的论文卷。返回 (论文数, 题数)。"""
    pname = f"{term} {BLOCK}"
    paper = session.scalar(
        select(Paper).where(
            Paper.subject_id == subject.id,
            Paper.source == "ruankao",
            Paper.name == pname,
        )
    )
    if paper is None:
        paper = Paper(
            name=pname,
            year=_year_of(term),
            subject_id=subject.id,
            duration_minutes=120,
            total_score=BLOCK_TOTAL,
            source="ruankao",
        )
        session.add(paper)
        session.flush()
        sec = PaperSection(
            paper_id=paper.id,
            module_id=essay_mod.id,
            name=BLOCK,
            sort=1,
            instructions="论文：从当期试题中任选一题，按规定结构写作（不少于 2000 字）。交卷后可用 AI 批改对照写作要点。",
        )
        session.add(sec)
        session.flush()
    sec = session.scalar(select(PaperSection).where(PaperSection.paper_id == paper.id))
    if sec is None:
        return (0, 0)

    # ---- 整卷换代 → 这张卷上的模考记录全部作废（详见 question_rebuild） ----
    purge_exam_records_for_paper(session, paper.id)

    # ---- 清旧：卷里挂着的论文题 + 旧题组 ----
    old_qids = [
        r[0]
        for r in session.execute(
            select(PaperQuestion.question_id).where(PaperQuestion.section_id == sec.id)
        ).all()
    ]
    if old_qids:
        # 题目换代 → 引用了这些题的模考记录连同作答一起删掉（详见 question_rebuild）
        purge_exam_records_for_questions(session, old_qids)
        session.execute(delete(AiCache).where(AiCache.question_id.in_(old_qids)))
        session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(old_qids)))
        session.execute(delete(PaperQuestion).where(PaperQuestion.section_id == sec.id))
        session.execute(delete(Question).where(Question.id.in_(old_qids)))
    old_groups = [
        g.id
        for g in session.scalars(
            select(QuestionGroup).where(
                QuestionGroup.module_id == essay_mod.id,
                QuestionGroup.title.like(f"{term} %"),
            )
        ).all()
    ] if False else []
    session.flush()

    # ---- 建新的：每道论文 = 一条 Question ----
    n_q = 0
    for sort_i, e in enumerate(essays):
        prompt = (e.get("prompt") or "").strip()
        if not prompt:
            continue
        points = (e.get("writing_points") or "").strip() or None
        row = Question(
            module_id=essay_mod.id,
            qtype="essay",
            number=None,
            stem=prompt,
            answer=points,
            year=_year_of(term),
            score=UNIT_SCORE,
            source_note=f"ruankao:essay:{term}:{sort_i + 1}"[:128],
            # 评分细则随题目走（不重建卷也能留住细则；重建时按指纹回填）
            raw=attach_rubric(
                {"term": term, "title": e.get("title"), "rebuilt": True},
                prompt,
                points or "",
                UNIT_SCORE,
                kind="essay",
            ),
        )
        session.add(row)
        session.flush()
        session.add(PaperQuestion(question_id=row.id, section_id=sec.id, sort=sort_i))
        n_q += 1

    # ---- 选做语义 + 卷面满分 ----
    n_essays = len([e for e in essays if (e.get("prompt") or "").strip()])
    if n_essays > CHOOSE:
        sec.choose_count = CHOOSE
        sec.choice_note = (
            f"真题是任选 1 道论文作答（每道 {UNIT_SCORE:g} 分，本部分满分 {BLOCK_TOTAL:g} 分）；"
            f"本题库共收录 {n_essays} 道候选 —— 请选 1 道练习。"
        )
    else:
        sec.choose_count = None
        sec.choice_note = (
            f"本部分共 {n_essays} 道论文，每道 {UNIT_SCORE:g} 分，全部作答"
            f"（该部分满分 {BLOCK_TOTAL:g} 分）。"
        )
    if paper.total_score is None or abs(float(paper.total_score) - BLOCK_TOTAL) > 0.05:
        paper.total_score = BLOCK_TOTAL
    return (n_essays, n_q)


def main(dry: bool) -> None:
    if not _FIXTURE.exists():
        print(f"缺少 fixture：{_FIXTURE}（先跑 scripts/build_gaoxiang_essay_fixture.py）")
        return
    payload = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    terms = payload.get("terms") or {}

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        essay_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.name == MODULE_NAME)
        )
        if essay_mod is None:
            print("没找到论文写作模块")
            return

        total_e = total_q = 0
        rebuilt = 0
        for term in sorted(terms):
            ne, nq = rebuild_term(session, subject, essay_mod, term, terms[term])
            if ne:
                rebuilt += 1
                total_e += ne
                total_q += nq
                print(f"  {term}: {ne} 道论文")
        session.flush()
        print(f"重建论文卷 {rebuilt} 套：{total_e} 道论文 / {total_q} 条题目")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
