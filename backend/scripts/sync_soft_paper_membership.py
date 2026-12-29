"""软考四科「综合知识」卷的**成员同步**：把该期次的题补齐进卷，并重排卷内顺序。

背景（2026-12-26）
------------------
`import_soft_exams.py` 导入客观卷时只在**卷不存在**的那一次挂题
（`if not created: continue`）→ 卷一旦建好，之后题库变了（补题、删题、
重复题被收敛）卷里都不会跟着变。

后果（实测）：网规 2013 下半年卷少了第 9 题、2023 下半年卷少了第 64 题 ——
这两道题当年被旧的同卷去重脚本当成「前一道题的冗余副本」摘掉了，成了**孤儿题**
（不在任何卷上，只在专项练习的抽题池里）。但它们**不是重复题**：
它们是同一道大题（印刷题号 (8)(9) / (13)(14)）的两个空位，题面与答案都不同
（见 `soft_multiblank_verdicts.json` 里的裁决）。

本脚本做什么
------------
对每个软考科目 / 期次：
  1. 找该期次**没挂任何卷**的题（孤儿）；
  2. 若它的（题干指纹 + 选项文字集合 + 答案文字）与卷里已有的题**完全一致**
     → 是真重复，**不挂**（挂上去学生就要做两遍）；
     否则 → **挂进卷**（补齐）；
  3. 按「原卷题号」重排 `sort`（卷内 1..N，无空洞）。

幂等：跑第二遍 0 改动。

用法（backend 目录）：
    .venv/bin/python -I scripts/sync_soft_paper_membership.py            # 审计
    .venv/bin/python -I scripts/sync_soft_paper_membership.py --apply    # 落库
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
from app.core.soft_exam import BLOCK_CHOICE, SUBJECTS  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """题干归一化指纹（与 `dedupe_soft_paper_dups.py` 同口径）。

    **「（不作答）」与「（ ）」必须区分**（⊘ vs ◻）—— 一道大题的两个空，
    题干其余部分一字不差、选项组相同，只是这两个括号的位置互换。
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
    """选项文字集合（指纹化，忽略顺序）。库里的 options 是 [{"key","text"}]。"""
    return frozenset(
        fingerprint(str(o.get("text") or "")) for o in (options or [])
    )


def answer_text(options, answer) -> str:
    """答案字母对应的选项文字（指纹化）。"""
    key = (answer or "").strip().upper()
    if not key:
        return ""
    for o in options or []:
        if str(o.get("key") or "").strip().upper() == key:
            return fingerprint(str(o.get("text") or ""))
    return ""


def term_of(q) -> str:
    """题目的「期次键」，与卷名 `f"{term} {BLOCK_CHOICE}"` 对齐。

    * 真题 → `2023年下半年`
    * 模拟卷 → `模拟卷1`（上游 `raw.term` 形如「2026年10月 模拟卷1」）

    真题期次**不能只从 `source_note` 里正则取** —— 分析师 2018/2019 两卷的
    上游 entry id 是 `analyst-real-2018-001` 这种**没有「年上/下半年」字样**的
    写法，只看 source_note 会把这两卷整卷判成「库里没有」→ 误挂 148 道题。
    所以以 `raw.term` 为准（导入时原样存了上游的期次串），source_note 只作兜底。
    """
    raw = getattr(q, "raw", None) or {}
    t = str(raw.get("term") or "").strip()
    if "模拟卷" in t:
        return "模拟卷" + t.split("模拟卷")[-1].strip()
    if t:
        return t
    m = re.search(r"(\d{4}年(?:上|下)半年)", getattr(q, "source_note", "") or "")
    return m.group(1) if m else ""


def main(apply: bool) -> None:
    added = 0
    skipped = 0
    with SessionLocal() as session:
        for sub in SUBJECTS:
            subject = session.scalar(select(Subject).where(Subject.code == sub.code))
            if subject is None:
                continue
            mod_ids = list(
                session.scalars(
                    select(Module.id).where(Module.subject_id == subject.id)
                ).all()
            )
            if not mod_ids:
                continue
            # 该科目的全部客观题（按 source_note 分期次）
            rows = session.scalars(
                select(Question).where(
                    Question.module_id.in_(mod_ids),
                    Question.qtype == "single_choice",
                    Question.source_note.like(f"ruankao:{sub.code}:%"),
                )
            ).all()
            by_term: dict[str, list[Question]] = defaultdict(list)
            for q in rows:
                by_term[term_of(q)].append(q)

            for term, qs in sorted(by_term.items()):
                if not term:
                    continue
                pname = f"{term} {BLOCK_CHOICE}"
                paper = session.scalar(
                    select(Paper).where(
                        Paper.subject_id == subject.id, Paper.name == pname
                    )
                )
                if paper is None:
                    continue
                sec = session.scalar(
                    select(PaperSection).where(PaperSection.paper_id == paper.id)
                )
                if sec is None:
                    continue

                cur = session.execute(
                    select(PaperQuestion, Question)
                    .join(Question, Question.id == PaperQuestion.question_id)
                    .where(PaperQuestion.section_id == sec.id)
                    .order_by(PaperQuestion.sort)
                ).all()
                in_paper = [q for _pq, q in cur]
                on_paper = {q.id for _pq, q in cur}
                # 卷里已有题的「身份键」（题干 + 选项 + 答案文字）
                seen = {
                    (
                        fingerprint(q.stem or ""),
                        opt_set(q.options),
                        answer_text(q.options, q.answer),
                    )
                    for q in in_paper
                }
                orphans = [
                    q for q in qs
                    if q.id not in on_paper
                    and not any(
                        (pq.question_id == q.id) for pq, _q in cur
                    )
                ]
                # 真正没挂任何卷的题
                truly_orphan = []
                for q in orphans:
                    hit = session.scalar(
                        select(PaperQuestion.id).where(
                            PaperQuestion.question_id == q.id
                        )
                    )
                    if hit is None:
                        truly_orphan.append(q)

                to_add = []
                for q in truly_orphan:
                    key = (
                        fingerprint(q.stem or ""),
                        opt_set(q.options),
                        answer_text(q.options, q.answer),
                    )
                    if key in seen:
                        print(f"[{sub.code}] {term}：孤儿 #{q.id}（{q.source_note}）"
                              f"与卷内某题完全相同 → 不挂")
                        skipped += 1
                        continue
                    to_add.append(q)
                if not to_add:
                    continue
                print(f"[{sub.code}] {term}（paper {paper.id}）：补 {len(to_add)} 题")
                for q in to_add:
                    print(f"     补: no={q.number} id={q.id} {q.source_note}")
                if apply:
                    for q in to_add:
                        session.add(
                            PaperQuestion(question_id=q.id, section_id=sec.id, sort=0)
                        )
                    session.flush()
                    # ---- 按「原卷题号」重排 sort（1..N，无空洞）----
                    rows2 = session.execute(
                        select(PaperQuestion, Question)
                        .join(Question, Question.id == PaperQuestion.question_id)
                        .where(PaperQuestion.section_id == sec.id)
                    ).all()
                    rows2.sort(
                        key=lambda t: (
                            t[1].number if t[1].number is not None else 10**6,
                            t[1].id,
                        )
                    )
                    for i, (pq, _q) in enumerate(rows2, 1):
                        pq.sort = i
                added += len(to_add)

        if apply:
            session.commit()
            print(f"\n已同步：补 {added} 题 · 跳过重复 {skipped} 题")
        else:
            session.rollback()
            print(f"\n可同步：补 {added} 题 · 跳过重复 {skipped} 题（加 --apply 落库）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
