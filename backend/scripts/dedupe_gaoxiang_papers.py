"""删除高项域里的**重复真题卷**（同一场考试被录成两个卷）。

背景（2026-12-17）：
  机考分批 → 同一场考试的题库有两个来源（awesome md 的「第N批次」整卷 +
  ruankao 题库的批次卷），两者内容重叠 30~40 题。入库后试卷列表里就出现
  「2024年上半年 第1批次 综合知识」和「2024年上半年 综合知识」两场几乎一样的卷，
  用户模考要选两次、答案也可能冲突。

判定口径：两卷的**题干指纹**重合 ≥ 30 题 → 认定为同一场考试。
保留哪一个：
  * 优先保留**题更多**的（信息量大的）；
  * 题数相同时保留**批次命名规范**的（带「第N批次」的那个），
    并把另一卷里**多出来的题**并进保留卷。

用法（backend 目录）：
  .venv/bin/python -I scripts/dedupe_gaoxiang_papers.py [--dry] [--threshold 30]
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    AnswerRecord, Paper, PaperQuestion, PaperSection, Question, Subject,
)

PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")
BATCH = re.compile(r"第\d批次")


def fingerprint(text: str) -> str:
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()


def main(dry: bool, threshold: int) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == "gaoxiang"))
        papers = session.scalars(
            select(Paper).where(Paper.subject_id == subject.id, Paper.source == "ruankao")
        ).all()
        info: dict[int, dict] = {}
        for p in papers:
            if "综合知识" not in (p.name or ""):
                continue
            sec = session.scalar(select(PaperSection).where(PaperSection.paper_id == p.id))
            if sec is None:
                continue
            rows = session.execute(
                select(Question.id, Question.stem, Question.number, Question.source_note)
                .join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .where(PaperQuestion.section_id == sec.id)
                .order_by(PaperQuestion.sort)
            ).all()
            if not rows:
                continue
            info[p.id] = {
                "paper": p, "section": sec, "rows": rows,
                "fps": {fingerprint(r[1]) for r in rows},
            }

        ids = list(info)
        merged = 0
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                A, B = info[a], info[b]
                inter = len(A["fps"] & B["fps"])
                if inter < threshold:
                    continue
                # 保留题多的；题数相同保留批次命名规范的
                keep_id, drop_id = (a, b) if len(A["rows"]) >= len(B["rows"]) else (b, a)
                if len(A["rows"]) == len(B["rows"]):
                    if BATCH.search(B["paper"].name) and not BATCH.search(A["paper"].name):
                        keep_id, drop_id = b, a
                K, D = info[keep_id], info[drop_id]
                # 把被删卷里「保留卷没有」的题并进保留卷
                keep_fps = K["fps"]
                added = 0
                for qid, stem, number, note in D["rows"]:
                    fp = fingerprint(stem)
                    if fp in keep_fps:
                        continue
                    q = session.get(Question, qid)
                    if q is None:
                        continue
                    q.number = None
                    session.flush()
                    max_sort = session.scalar(
                        select(PaperQuestion.sort)
                        .where(PaperQuestion.section_id == K["section"].id)
                        .order_by(PaperQuestion.sort.desc()).limit(1)
                    )
                    session.add(PaperQuestion(
                        question_id=qid, section_id=K["section"].id, sort=(max_sort or 0) + 1
                    ))
                    keep_fps.add(fp)
                    added += 1
                # 删掉被合并卷的挂靠与卷本身（题保留在保留卷里）
                drop_ids = [r[0] for r in D["rows"]]
                purge_exam_records_for_questions(session, drop_ids)
                session.execute(
                    delete(AnswerRecord).where(
                        AnswerRecord.question_id.in_(drop_ids),
                        AnswerRecord.exam_id.is_(None),
                    )
                )
                session.execute(
                    delete(PaperQuestion).where(PaperQuestion.section_id == D["section"].id)
                )
                session.delete(D["section"])
                session.delete(D["paper"])
                merged += 1
                print(f"  合并「{D['paper'].name}」→ 「{K['paper'].name}」"
                      f"（重叠 {inter} 题，迁入 {added} 道）")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print(f"已提交；合并 {merged} 卷")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--threshold", type=int, default=30)
    args = ap.parse_args()
    main(args.dry, args.threshold)
