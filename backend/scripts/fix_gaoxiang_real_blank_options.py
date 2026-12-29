"""高项「历年真题」配套空选项：把同一大题的空选项挂回同一张卷。

背景（2026-12-17）：
  软考上午卷里有一类题：**一道题里带两个空**，选项按空拆成两组，
  库里的上游数据把两组选项拆成了**三条**记录：
    * 主记录（带题干 + 第一空的选项）；
    * 第二空的选项（题干与主记录几乎相同，选项是「148/150/154/160」）；
    * 第三空的选项（选项是「0/3/5/9」）。
  导入后只有主记录挂上了卷，另外两条成了**孤儿** ——
  学生在卷上做完 (29)(30) 两个空，只看到第一空的选项；
  在「专项练习」里又可能抽到第二/第三空的记录（题干一样、答案不同）。

本脚本（幂等，带 --dry）：
  * 找出「孤儿 + 题干被卷上某题包含」的配对；
  * 把孤儿挂到**同一张卷**、紧跟主记录之后（sort + 0.5 → 整数化排序）；
  * 答案与主记录不同属正常（不同空的答案本来就不同）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_real_blank_options.py [--dry]
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

TRACK = "gaoxiang"
MODULE_CODE = "gx_real"

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return _PUNCT.sub("", t).lower()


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
            print("没找到历年真题模块")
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

        # 卷上题（按题干指纹索引）
        on_qs = [q for q in qs if q.id in on_paper]
        added = 0
        for q in orphans:
            fq = fingerprint(q.stem or "")
            if len(fq) < 20:
                continue
            parent = next(
                (
                    p
                    for p in on_qs
                    if fingerprint(p.stem or "").startswith(fq[: len(fq) - 4])
                    or fingerprint(p.stem or "").startswith(fq)
                ),
                None,
            )
            if parent is None:
                continue
            # 主记录在哪个分区 / 卷
            row = session.execute(
                select(PaperQuestion.section_id, PaperQuestion.sort, Paper.id)
                .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
                .join(Paper, Paper.id == PaperSection.paper_id)
                .where(PaperQuestion.question_id == parent.id)
                .limit(1)
            ).first()
            if row is None:
                continue
            sec_id, sort, paper_id = row
            exists = session.scalar(
                select(PaperQuestion.id).where(
                    PaperQuestion.section_id == sec_id,
                    PaperQuestion.question_id == q.id,
                )
            )
            if exists:
                continue
            session.add(
                PaperQuestion(
                    question_id=q.id, section_id=sec_id, sort=int(sort) + 1, group_id=None
                )
            )
            added += 1
            paper = session.get(Paper, paper_id)
            print(f"  挂回 {paper.name if paper else paper_id}: #{q.id}（主记录 #{parent.id}）")

        session.flush()
        print(f"配套空选项挂回卷 {added} 道")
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
