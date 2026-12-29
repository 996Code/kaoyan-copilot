"""清掉**同一卷内**的重复题（题干指纹 + 答案都相同）。

背景（2026-12-17）
------------------
高项真题卷是「一道大题拆成多条 Question」的合题结构，上游有时把**同一道题在
同一卷里存了两份**（例如「综合知识模拟题1」里第 60 / 62 两道：
题干只差「哪一空要答」的标注，答案都是 B）→ 学生做卷时白做一遍。

判据（严）：
  * 同一张卷内；
  * 题干指纹相同（`app.core.gaoxiang_sources.fingerprint`，空括号算占位符）；
  * **答案相同**（答案不同说明确实是两道不同的题 → 不动）；
  * 选项一一对应（`_opt_map` 能对上）。

处理：保留**第一个**（卷内靠前 = 原卷顺序靠前），删掉后面的；
连带清理引用（模考记录 / 错题 / 收藏 / 复习卡）。

用法（backend 目录）：
  .venv/bin/python -I scripts/dedupe_gaoxiang_volume_dups.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.gaoxiang_sources import fingerprint  # noqa: E402
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    FavoriteQuestion,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    ReviewCard,
    ReviewLog,
    Subject,
    WrongItem,
    question_knowledge_point,
)
from sqlalchemy import delete  # noqa: E402

TRACK = "gaoxiang"


def _opt_map(a: dict, b: dict) -> bool:
    """两组选项能不能一一对应（简版：指纹后逐位比较）。"""
    if not a or not b or len(a) != len(b):
        return False
    fa = {k: fingerprint(v) for k, v in a.items()}
    fb = {k: fingerprint(v) for k, v in b.items()}
    ka, kb = sorted(fa), sorted(fb)
    if all(fa[k] == fb[k] for k in ka):
        return True
    # 允许选项顺序不同：逐个找匹配（4 个选项，暴力足够）
    import itertools
    for perm in itertools.permutations(kb):
        if all(fa[k] == fb[p] for k, p in zip(ka, perm)):
            return True
    return False


def main(dry: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        papers = session.scalars(
            select(Paper).where(Paper.subject_id == subject.id)
        ).all()

        n_del = 0
        for paper in papers:
            rows = session.execute(
                select(PaperQuestion.id, PaperQuestion.sort, Question.id,
                       Question.stem, Question.answer, Question.options)
                .select_from(PaperQuestion)
                .join(Question, Question.id == PaperQuestion.question_id)
                .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
                .where(PaperSection.paper_id == paper.id)
                .order_by(PaperQuestion.sort)
            ).all()
            if len(rows) < 2:
                continue
            seen: dict[tuple, tuple] = {}
            for pqid, sort, qid, stem, ans, opts in rows:
                a = (ans or "").strip().upper()
                if len(a) != 1 or a not in "ABCD":
                    continue
                o = {}
                if isinstance(opts, list):
                    o = {x.get("key"): (x.get("text") or "") for x in opts}
                elif isinstance(opts, dict):
                    o = opts
                fp = fingerprint(stem or "")
                key = (fp, a)
                if key in seen:
                    prev_sort, prev_qid, prev_opts = seen[key]
                    if not _opt_map(prev_opts, o):
                        continue        # 选项对不上 → 是两道不同的题
                    print(f"  {paper.name}: sort={sort} id={qid} 与 sort={prev_sort} "
                          f"id={prev_qid} 重复（指纹+答案相同）")
                    n_del += 1
                    if dry:
                        continue
                    purge_exam_records_for_questions(session, [qid])
                    session.execute(delete(AiCache).where(AiCache.question_id == qid))
                    session.execute(
                        delete(AnswerRecord).where(
                            AnswerRecord.question_id == qid,
                            AnswerRecord.exam_id.is_(None),
                        )
                    )
                    session.execute(delete(WrongItem).where(WrongItem.question_id == qid))
                    session.execute(
                        delete(FavoriteQuestion).where(FavoriteQuestion.question_id == qid)
                    )
                    card_ids = [
                        r[0] for r in session.execute(
                            select(ReviewCard.id).where(
                                ReviewCard.card_type == "wrong_question",
                                ReviewCard.ref_id == qid,
                            )
                        ).all()
                    ]
                    if card_ids:
                        session.execute(delete(ReviewLog).where(ReviewLog.card_id.in_(card_ids)))
                    session.execute(
                        delete(ReviewCard).where(
                            ReviewCard.card_type == "wrong_question",
                            ReviewCard.ref_id == qid,
                        )
                    )
                    session.execute(
                        delete(question_knowledge_point).where(
                            question_knowledge_point.c.question_id == qid
                        )
                    )
                    session.execute(delete(PaperQuestion).where(PaperQuestion.id == pqid))
                    session.execute(delete(Question).where(Question.id == qid))
                    continue
                seen[key] = (sort, qid, o)
        if dry:
            print(f"（dry-run）将删掉 {n_del} 道重复题")
            return
        session.commit()
        print(f"已删掉 {n_del} 道同卷重复题")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
