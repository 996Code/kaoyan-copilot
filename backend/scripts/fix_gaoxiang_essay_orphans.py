"""高项「论文写作」孤儿论文清理：重复的去重、独有的并入对应期次的候选池。

背景（2026-12-17，体检发现）：
  gx_essay（论文写作）模块 130 道题里只有 66 道挂在卷上，
  **64 道是孤儿** —— 它们会出现在「专项练习」的抽题池里，但
  从来没进过任何模考卷。分两类：

    ① **重复**（49 道）：同一道论文在库里有两份 —— 卷上那份 stem 是
       「试题一：论信息系统项目的范围管理…」，孤儿那份 stem 是
       「论信息系统项目的范围管理\n\n试题一：论信息系统项目的范围管理…」
       （多了个标题行）。学生在专项练习里做「2021年上半年」，抽到的
       是同一个题目的两份副本，浪费一次作答机会。
    ② **独有**（15 道）：真的没在卷上的论文题 —— 直接删掉等于
       丢数据，应并进对应期次的候选池（考试是「N 选 1」，多几道候选
       反而更接近真实）。

本脚本（幂等，带 --dry）：
  1. 重复的孤儿 → 删除（连带作答/缓存/模考记录）；
  2. 独有的孤儿 → 挂进该期次的论文卷候选池；
  3. 重算各卷的选做语义（choose_count / choice_note）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_essay_orphans.py [--dry]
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
from app.core.question_rebuild import (  # noqa: E402
    purge_exam_records_for_questions,
)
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

TRACK = "gaoxiang"
MODULE_CODE = "gx_essay"
BLOCK = "论文"
# 考试口径：论文从候选里任选 1 道，每道 75 分，该块满分 75
UNIT_SCORE = 75.0
BLOCK_TOTAL = 75.0
CHOOSE = 1
# 重复判定：孤儿 stem 的指纹是卷上题指纹的**后缀**（多一个标题行）
DUP_THRESHOLD = 40


def fingerprint(text: str) -> str:
    """指纹：去空白 + NFKC + 去标点（与 dedupe 脚本同一套口径）。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return re.sub(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]", "", t).lower()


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


def main(dry: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        mod = session.scalar(
            select(Module).where(
                Module.subject_id == subject.id, Module.code == MODULE_CODE
            )
        )
        if mod is None:
            print("没找到论文写作模块")
            return

        sec_ids = list(
            session.scalars(
                select(PaperSection.id).where(PaperSection.module_id == mod.id)
            ).all()
        )
        on_paper = {
            r[0]
            for r in session.execute(
                select(PaperQuestion.question_id).where(
                    PaperQuestion.section_id.in_(sec_ids)
                )
            ).all()
        }
        qs = session.scalars(select(Question).where(Question.module_id == mod.id)).all()
        orphans = [q for q in qs if q.id not in on_paper]

        by_term: dict[str, dict[str, list[Question]]] = defaultdict(
            lambda: {"on": [], "orph": []}
        )
        for q in qs:
            term = (q.raw or {}).get("term") or ""
            by_term[term]["on" if q.id in on_paper else "orph"].append(q)

        drop_ids: list[int] = []
        unique: list[tuple[str, Question]] = []
        for term, d in by_term.items():
            on_fps = [(q, fingerprint(q.stem or "")) for q in d["on"]]
            for q in d["orph"]:
                qf = fingerprint(q.stem or "")
                dup = any(
                    qf.endswith(ofp) and len(ofp) >= DUP_THRESHOLD
                    for _p, ofp in on_fps
                )
                if not dup:
                    # 再看一眼：卷上题是不是孤儿的**前缀**（另一种方向）
                    dup = any(
                        ofp.endswith(qf) and len(qf) >= DUP_THRESHOLD
                        for _p, ofp in on_fps
                    )
                if dup:
                    drop_ids.append(q.id)
                else:
                    unique.append((term, q))

        # ---- 删重复 ----
        if drop_ids:
            purge_question(session, drop_ids)
            session.flush()
        print(f"删除重复孤儿论文 {len(drop_ids)} 道")

        # ---- 独有的并入对应期次的候选池 ----
        added = 0
        for term, q in unique:
            paper = session.scalar(
                select(Paper).where(
                    Paper.subject_id == subject.id,
                    Paper.source == "ruankao",
                    Paper.name == f"{term} {BLOCK}",
                )
            )
            if paper is None:
                print(f"  找不到论文卷 {term} {BLOCK}，跳过 #{q.id}")
                continue
            sec = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if sec is None:
                continue
            exists = session.scalar(
                select(PaperQuestion.id).where(
                    PaperQuestion.section_id == sec.id,
                    PaperQuestion.question_id == q.id,
                )
            )
            if exists:
                continue
            sort_i = session.scalar(
                select(PaperQuestion.sort).where(PaperQuestion.section_id == sec.id)
                .order_by(PaperQuestion.sort.desc())
                .limit(1)
            ) or 0
            session.add(
                PaperQuestion(
                    question_id=q.id,
                    section_id=sec.id,
                    sort=int(sort_i) + 1,
                    group_id=None,
                )
            )
            added += 1
        session.flush()
        print(f"独有论文并入候选池 {added} 道")

        # ---- 重算选做语义 ----
        fixed = 0
        for sec in session.scalars(
            select(PaperSection).where(PaperSection.module_id == mod.id)
        ).all():
            paper = session.get(Paper, sec.paper_id)
            if paper is None:
                continue
            n = session.execute(
                select(PaperQuestion.question_id).where(
                    PaperQuestion.section_id == sec.id
                )
            ).all()
            cnt = len(n)
            if cnt == 0:
                continue
            if cnt > CHOOSE:
                sec.choose_count = CHOOSE
                sec.choice_note = (
                    f"选做：考试时从候选论文中任选 1 道作答（每道 75 分），"
                    f"本题库共收录 {cnt} 道候选 —— 请选 1 道，"
                    f"该部分满分 {BLOCK_TOTAL:g} 分。"
                )
            else:
                sec.choose_count = None
                sec.choice_note = (
                    f"本部分共 {cnt} 道论文，每道 75 分，全部作答"
                    f"（该部分满分 {BLOCK_TOTAL:g} 分）。"
                )
            paper.total_score = BLOCK_TOTAL
            fixed += 1
        print(f"重算选做语义 {fixed} 套")

        session.flush()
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
