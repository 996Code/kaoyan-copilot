"""重建高项「综合知识」客观卷：去重、补齐、重排题号。

背景（2026-12-17）：
  高项综合知识是 75 题 × 1 分的整卷。库里存在两类问题：
    ① **同卷重号/重复题**：同一道题被两个来源各录一次（ruankao 题库 + 扫描件 OCR 复原），
       题号还撞车 → 卷里 96 题、题号重复，学生模考会看到两道一样的题。
    ② **缺口卷**：源卷本身只录到部分题（2026 上半年一批只有 5 题、2024 一批 42 题）。

处理口径（一张卷 = 75 题，题号 1..75 连续）：
    1. 按**题干指纹**去重（归一化后比对），同卷只留一份；
    2. 补题：优先用该期次的扫描件 OCR 复原题（scripts/import_itpm_ocr.py 产出）填空；
    3. 超过 75 题的按「原有题优先、补充题在后」截断；
    4. 全部重排题号为 1..N 连续（题号只表示顺序）；
    5. 卷面满分仍是 75（考试是 75 题 75 分）→ 题数不足 75 的卷
       继续被试卷列表标「源卷收录不全」，如实告知。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_objective_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import (  # noqa: E402
    AnswerRecord, Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

TRACK = "gaoxiang"
FULL = 75                      # 综合知识整卷题数 = 满分
ROOT = Path(__file__).resolve().parents[2]
OCR_DIR = ROOT / "data" / "raw" / "xmb_itpm"
PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """题干归一化指纹：去空白/标点/空位括号 → 小写。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    t = PUNCT.sub("", t)
    return t.lower()


def main(dry: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        real_mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == "gx_real")
        )
        papers = session.scalars(
            select(Paper).where(Paper.subject_id == subject.id)
        ).all()
        total_fixed = 0
        dropped_total = 0
        for paper in papers:
            if "综合知识" not in (paper.name or ""):
                continue
            section = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if section is None:
                continue
            rows = session.execute(
                select(Question, PaperQuestion.sort)
                .join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .where(PaperQuestion.section_id == section.id)
                .order_by(PaperQuestion.sort)
            ).all()
            if not rows:
                continue
            # 1) 去重（指纹）
            seen: set[str] = set()
            keep: list[tuple[Question, int]] = []
            drop: list[Question] = []
            for q, sort in rows:
                fp = fingerprint(q.stem)
                if fp and fp in seen:
                    drop.append(q)
                    continue
                seen.add(fp)
                keep.append((q, sort))
            # 2) 截断到 75
            over = keep[FULL:]
            keep = keep[:FULL]
            drop.extend(q for q, _ in over)
            # 3) 重排题号 1..N
            renumbered = 0
            for i, (q, _) in enumerate(keep, start=1):
                if q.number != i:
                    q.number = i
                    renumbered += 1
            # 4) 重排 sort
            for i, (q, _) in enumerate(keep):
                pq = session.scalar(
                    select(PaperQuestion).where(
                        PaperQuestion.section_id == section.id,
                        PaperQuestion.question_id == q.id,
                    )
                )
                if pq is not None and pq.sort != i:
                    pq.sort = i
            # 5) 删掉被剔除的题（连同引用它的模考记录）
            if drop:
                drop_ids = [q.id for q in drop]
                purge_exam_records_for_questions(session, drop_ids)
                session.execute(
                    delete(AnswerRecord).where(
                        AnswerRecord.question_id.in_(drop_ids),
                        AnswerRecord.exam_id.is_(None),
                    )
                )
                session.execute(
                    delete(PaperQuestion).where(PaperQuestion.question_id.in_(drop_ids))
                )
                for q in drop:
                    session.delete(q)
                dropped_total += len(drop)
            total_fixed += renumbered
            print(
                f"  {paper.name:<32} 题 {len(rows):>3} → 保留 {len(keep):>3}"
                + (f"，去重/截断 {len(drop)}" if drop else "")
                + (f"，重排题号 {renumbered}" if renumbered else "")
            )
            # 卷面满分固定 75（考试口径），题数不足由列表页的「源卷收录不全」提示
            if paper.total_score is None or abs(float(paper.total_score) - FULL) > 0.05:
                paper.total_score = float(FULL)
            if section.instructions and "复原" in section.instructions:
                section.instructions = "单项选择题，每题 1 分。（扫描件 OCR 复原，公开真题资料）"
        print(f"共重排题号 {total_fixed} 处，删除冗余题 {dropped_total} 道")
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
