"""删除「同一份卷里出现同一道题」的冗余副本。

问题（2026-12-24 审计发现）
--------------------------
上游多源合并时，同一道题被写了两遍（不同来源、不同题号）：
  * 架构师 2016 下半年：#2（PDF 源）与 #4（Markdown 源）是同一道题；
  * 网规师 2023 下半年：#31 与 #64 是同一道题（上游 md 里第 64 题整段复制了第 31 题）；
  * 高项 2017 下 / 2018 上 / 2020 下 / 2022 上：ITPM 源与「gx:」源各写一遍，
    而且两边的**答案还不一样**（一份对一份错）。

判据（保守，只删有把握的）：
  * 同一份卷 + 题面（去空白）与选项完全相同；
  * 两条的**答案相同** → 纯冗余，删掉题号靠后 / 来源较弱的那份；
  * 两条的**答案不同** → 是「同题两答案」冲突，**不自动删**，只报告
    （答案对错要人工裁决）。

用法（backend 目录）：
    .venv/bin/python -I scripts/dedupe_paper_questions.py            # 审计
    .venv/bin/python -I scripts/dedupe_paper_questions.py --apply    # 落库
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AnswerRecord,
    FavoriteQuestion,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    WrongItem,
    question_knowledge_point,
)

_WS = re.compile(r"\s+")


def norm(text: str) -> str:
    return _WS.sub("", text or "")


def collect(sess):
    rows = sess.execute(
        select(PaperQuestion, Question, PaperSection, Paper)
        .join(Question, PaperQuestion.question_id == Question.id)
        .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
        .join(Paper, PaperSection.paper_id == Paper.id)
    ).all()
    by_paper: dict[int, list] = defaultdict(list)
    for pq, q, sec, p in rows:
        by_paper[p.id].append((pq, q, p))
    for lst in by_paper.values():
        lst.sort(key=lambda t: t[0].sort or 0)
    return by_paper


def pick_survivor(entries):
    """同一道题的多个副本里留哪一个。

    优先留「来源更规范」的：
      * `ruankao:<subject>:real-<term>-NNN` 这类题库源 > `gx:`/`kb-knowledge` 派生源；
      * 同级则留题号更靠前的（= 卷里顺序更早，符合「先出现的是正本」）。
    """
    def rank(entry):
        _pq, q, _p = entry
        src = q.source_note or ""
        if src.startswith("ruankao:"):
            return (0, 0)
        if src.startswith("gwy:") or src.startswith("gx:"):
            return (1, 0)
        return (2, 0)

    ordered = sorted(entries, key=lambda e: (rank(e), e[0].sort or 0))
    return ordered[0]


def main(apply: bool = True) -> None:
    removed = 0
    conflicts = 0
    with SessionLocal() as sess:
        by_paper = collect(sess)
        for pid, items in by_paper.items():
            groups: dict[tuple, list] = defaultdict(list)
            for pq, q, p in items:
                # **空题面不参与去重**：英二完形/新题型的题面本来���空，
                # 靠「题组材料」区分 → 一旦按空题面判重就会把同篇的题全并掉
                if not (q.stem or "").strip():
                    continue
                groups[(norm(q.stem), str(q.options))].append((pq, q, p))
            for key, entries in groups.items():
                if len(entries) < 2:
                    continue
                answers = {q.answer for _pq, q, _p in entries}
                pname = entries[0][2].name
                if len(answers) > 1:
                    conflicts += 1
                    print(f"[{pname}] ⚠️ 同题不同答案（不自动删）：")
                    for pq, q, p in entries:
                        print(
                            f"     #{q.number} id={q.id} ans={q.answer} src={q.source_note}"
                            f" | {q.stem[:70]!r}"
                        )
                    continue
                keep = pick_survivor(entries)
                print(f"[{pname}] 同题重复 {len(entries)} 份 → 留 #{keep[1].number}（{keep[1].source_note}）")
                for pq, q, p in entries:
                    if q.id == keep[1].id:
                        continue
                    print(f"     删 #{q.number} id={q.id} src={q.source_note}")
                    if apply:
                        sess.execute(delete(PaperQuestion).where(PaperQuestion.id == pq.id))
                        sess.execute(
                            delete(question_knowledge_point).where(
                                question_knowledge_point.c.question_id == q.id
                            )
                        )
                        sess.execute(delete(AnswerRecord).where(AnswerRecord.question_id == q.id))
                        sess.execute(delete(WrongItem).where(WrongItem.question_id == q.id))
                        sess.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id == q.id))
                        sess.delete(q)
                        sess.flush()
                    removed += 1
        if apply:
            sess.commit()
            print(f"\n已删除冗余题目 {removed} 道")
        else:
            print(f"\n可删冗余 {removed} 道 · 答案冲突 {conflicts} 组（加 --apply 落库）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
