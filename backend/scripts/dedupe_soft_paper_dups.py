"""软考域「同卷重复题」清理：把同一份卷里**同一道题**的多份副本收敛成一份。

背景（2026-12-26 审计）
------------------------
软考四科（分析师 / 架构师 / 网规师 / 规管师）的题库是多源合并的
（上游 md / PDF / awesome-ruankao / qicoder），**同一道题在不同源里各存一份**，
只是选项顺序被打乱过 → 落到库里就是同一份卷里出现**两道题面一字不差**的题。

实测（修完多空题答案之后）：

  * 架构师 2016 下半年：第 2 题与第 4 题是同一道「RTOS 内核与应用程序的接口」；
  * 网规 2023 下半年：第 2/53、第 6/70、第 49/63、第 31/64 四组重复；
  * 网规 2024 下半年：第 5/44/53、第 10/35、第 31/63 三组重复；
  * 网规 2025 下半年：第 1/9 重复；
  * 规管师 2024 下半年：第 6/40、第 19/50、第 41/52 三组重复；
  * 规管师 2025 下半年：第 4/34、第 27/46/70 两组重复。

**这些重复在原卷里就存在**（rkpass 原卷页逐题核对：网规 2023 下半年原卷 75 题里
就有 q2≡q53、q6≡q70、q31≡q64、q49≡q63 四组重复）→ 上游是照抄原卷，
我们**不该把它当"多了一道题"**，但也**不能让学生做两遍**。

处置口径
--------
1. **同一道题**（题干指纹相同 + 选项文字集合相同）→ 保留**题号最小**的那份
   （= 原卷里先出现的那道），删掉其余副本（连带它们的作答 / 错题 / 收藏 / 考点挂接）。
   * 选项**顺序**不同不算「不同的题」——按选项文字集合比对。
   * 答案**文字**不同 → 是上游两个来源给了不同答案（真冲突）→ **不自动删**，
     只把两份的答案统一到「解析更详细 / 有裁决支持」的那一份，并打
     `answer_disputed` 标记（前端显示警示），让人工裁决表来定。
2. **题干相同但选项组不同** → 是「一题多空」的两个空（每空一组选项）→ **不动**。

用法（backend 目录）：
    .venv/bin/python -I scripts/dedupe_soft_paper_dups.py            # 审计
    .venv/bin/python -I scripts/dedupe_soft_paper_dups.py --apply    # 落库
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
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
    Subject,
    WrongItem,
    question_knowledge_point,
)

# 软考高级资格的四个科目（高项走另一条管线，见 rebuild_gaoxiang_objective_papers.py）
SUBJECT_CODES = ("analyst", "architect", "network", "planner")

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """题干归一化指纹：去空白/标点、把空位括号统一成占位符、小写。

    **「（不作答）」与「（ ）」必须区分开**（◻ vs ⊘）——
    一道原题含两个空时，上游把它拆成两条 Question：本题要答的那个空是「（ ）」，
    兄弟空被标成「（不作答）」。两条的**题干其余部分一字不差**、**选项组相同**，
    只是「（ ）」与「（不作答）」的位置互换 —— 那是**一道大题的两个空**，
    不是重复题。占位符混成一个 → 两条被误判成重复 → 报一堆假的「同题两答案」。

    其余的括号（带题号 / 带正文）统一成 ◻。
    """
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*不作答\s*[)）]", "⊘", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    t = _PUNCT.sub("", t)
    return t.lower()


def opt_set(options) -> frozenset[str]:
    """选项的**文字集合**（指纹化）—— 判断「是不是同一组选项」用。"""
    return frozenset(fingerprint(str(o.get("text") or "")) for o in (options or []))


def answer_text(options, answer) -> str:
    """答案字母对应的**选项文字**（指纹化）。"""
    key = (answer or "").strip().upper()
    if not key:
        return ""
    for o in options or []:
        if str(o.get("key") or "").strip().upper() == key:
            return fingerprint(str(o.get("text") or ""))
    return ""


def purge_question(session, qids: list[int]) -> None:
    """删题前清掉所有引用（外键都在这里）。"""
    if not qids:
        return
    purge_exam_records_for_questions(session, qids)
    session.execute(delete(AiCache).where(AiCache.question_id.in_(qids)))
    session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(qids)))
    session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(qids)))
    session.execute(delete(WrongItem).where(WrongItem.question_id.in_(qids)))
    session.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id.in_(qids)))
    session.execute(
        delete(ReviewCard).where(
            ReviewCard.card_type == "wrong_question", ReviewCard.ref_id.in_(qids)
        )
    )
    session.execute(
        delete(question_knowledge_point).where(
            question_knowledge_point.c.question_id.in_(qids)
        )
    )
    session.execute(delete(Question).where(Question.id.in_(qids)))


def main(apply: bool) -> None:
    removed = 0
    synced = 0
    disputed = 0
    with SessionLocal() as session:
        for code in SUBJECT_CODES:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                continue
            mod_ids = list(
                session.scalars(
                    select(Module.id).where(Module.subject_id == subject.id)
                ).all()
            )
            if not mod_ids:
                continue
            rows = session.execute(
                select(
                    PaperQuestion,
                    PaperSection,
                    Paper,
                    Question,
                )
                .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
                .join(Paper, Paper.id == PaperSection.paper_id)
                .join(Question, Question.id == PaperQuestion.question_id)
                .where(
                    Question.module_id.in_(mod_ids),
                    Question.qtype == "single_choice",
                )
                .order_by(Paper.id, PaperQuestion.sort)
            ).all()
            by_paper: dict[int, list] = defaultdict(list)
            for pq, sec, paper, q in rows:
                by_paper[paper.id].append((pq, paper, q))

            for pid, items in by_paper.items():
                groups: dict[tuple, list] = defaultdict(list)
                for pq, paper, q in items:
                    if not (q.stem or "").strip():
                        continue
                    groups[(fingerprint(q.stem), opt_set(q.options))].append((pq, paper, q))
                for _key, grp in groups.items():
                    if len(grp) < 2:
                        continue
                    # 题号最小的那份是正本（= 原卷里先出现的那道）
                    grp.sort(key=lambda t: (t[2].number or 0, t[0].sort or 0))
                    keep = grp[0][2]
                    rest = grp[1:]
                    answers = {answer_text(q.options, q.answer) for _pq, _p, q in grp}
                    pname = grp[0][1].name
                    if len(answers) > 1:
                        # 上游两个来源给了不同答案 → 不擅自删，两份都留，
                        # 统一到「解析更详细」的那份，并标记争议。
                        best = max(grp, key=lambda t: len(t[2].analysis or ""))
                        if best[2].id != keep.id and best[2].answer != keep.answer:
                            keep.answer = best[2].answer
                            synced += 1
                        for _pq, _p, q in grp:
                            raw = dict(q.raw or {})
                            raw["answer_disputed"] = True
                            q.raw = raw
                        disputed += 1
                        print(
                            f"[{pname}] ⚠️ 同题两答案（保留 {len(grp)} 份并标记争议）："
                            f"{[ (q.number, q.answer) for _pq,_p,q in grp ]}"
                        )
                        continue
                    print(f"[{pname}] 同题重复 {len(grp)} 份 → 留 #{keep.number}"
                          f"（id={keep.id}）")
                    for _pq, _p, q in rest:
                        print(f"     删 #{q.number} id={q.id} src={q.source_note}")
                        if apply:
                            purge_question(session, [q.id])
                    removed += len(rest)
        if apply:
            session.commit()
            print(f"\n已删除重复题 {removed} 道；答案统一 {synced} 处；争议标记 {disputed} 处")
        else:
            session.rollback()
            print(f"\n可删重复题 {removed} 道 · 答案统一 {synced} 处 · 争议标记 {disputed} 处"
                  "（加 --apply 落库）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
