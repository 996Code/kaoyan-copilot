"""申论主观题分值回填：补齐 NULL 分值 + 让卷面满分与各题分值之和自洽。

背景（2026-12-16）：
  import_shenlun.py 原来只认「（20分）」这种裸分值写法，申论题面实际有十几种写法
  （「（本题20分，250字以内）」「（不超过350字，分值20分）」「（每小题5分，共20分）」
  「（30分**）」…）→ 69 道题分值为 NULL。这些题所在卷的卷面满分是按「有分值的题求和」
  算的，分值缺失 → 卷面满分与实际可得分对不上，模考交卷后总分算不准。

本脚本做两件事（幂等）：
  1. 对 NULL 分值的题按更宽的正则重新解析分值（与 import_shenlun.py 同一套规则）；
  2. 仍然拿不到分值的题，按其所在卷「卷面满分 − 已有分值之和」均摊到该卷缺分题上；
     若该卷缺分题按均摊后仍超出（卷面满分本身按旧口径算小了），就把卷面满分修正为
     各题分值之和——**卷面显示的满分必须等于各题分值之和**，否则报告页总分无意义。

用法（backend 目录）：.venv/bin/python -I scripts/fix_shenlun_scores.py [--dry]
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models.catalog import Module, Subject  # noqa: E402
from app.models.paper import Paper, PaperQuestion, PaperSection  # noqa: E402
from app.models.question import Question  # noqa: E402

TRACK = "gongkao"

SCORE_RE = re.compile(r"[（(](\d+)\s*分[）)]")
SCORE_ANY_RE = re.compile(r"[（(]([^）)]{0,40}?(\d+)\s*分[^）)]{0,40}?)[）)]")
SCORE_LOOSE_RE = re.compile(r"(\d+)\s*分")
SCORE_PER_ITEM_RE = re.compile(r"[（(]每\s*小题\s*(\d+)\s*分\s*[,，]\s*共\s*\d+\s*分[）)]")


def parse_score(stem: str, requirement: str | None) -> int | None:
    """从题面/作答要求里解析分值；解析不出来返回 None。"""
    stem = stem or ""
    requirement = requirement or ""
    m = SCORE_RE.search(stem)
    if m:
        return int(m.group(1))
    if requirement:
        m = SCORE_RE.search(requirement)
        if m:
            return int(m.group(1))
    for text in (stem, requirement):
        m = SCORE_ANY_RE.search(text)
        if not m:
            continue
        inner = m.group(1)
        if SCORE_PER_ITEM_RE.search(m.group(0)):
            m2 = re.search(r"共\s*(\d+)\s*分", inner)
            if m2:
                return int(m2.group(1))
            continue
        nums = SCORE_LOOSE_RE.findall(inner)
        if nums:
            return int(nums[-1])
    return None


def main(dry: bool) -> None:
    with SessionLocal() as session:
        # 申论域题目（模块 code = gw_shenlun）
        sub = session.scalar(select(Subject).where(Subject.track == TRACK, Subject.code == "shenlun"))
        if sub is None:
            print("没找到申论科目，先跑 import_shenlun.py")
            return

        qrows = session.execute(
            select(Question)
            .join(Module, Module.id == Question.module_id)
            .where(Module.subject_id == sub.id)
        ).scalars().all()

        # 1) 补 NULL 分值
        fixed = 0
        for q in qrows:
            if q.score is not None:
                continue
            raw = q.raw or {}
            req = raw.get("requirement")
            if not req:
                m = re.search(r"\*\*作答要求：\*\*\s*(.*)", q.stem or "", re.S)
                req = m.group(1).strip() if m else ""
            s = parse_score(q.stem, req)
            if s:
                q.score = float(s)
                fixed += 1
        session.flush()
        print(f"补分值：{fixed} 道")

        # 2) 按卷均摊仍缺分的题，并把卷面满分修正为各题分值之和
        papers = session.scalars(
            select(Paper).where(Paper.subject_id == sub.id)
        ).all()
        adjusted = 0
        for p in papers:
            qids = session.scalars(
                select(PaperQuestion.question_id)
                .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
                .where(PaperSection.paper_id == p.id)
            ).all()
            if not qids:
                continue
            qs = [session.get(Question, qid) for qid in qids]
            qs = [q for q in qs if q is not None]
            missing = [q for q in qs if q.score is None]
            got = sum(float(q.score or 0) for q in qs)
            if missing:
                total = float(p.total_score or 0)
                rest = max(0.0, total - got)
                per = round(rest / len(missing), 2) if missing else 0.0
                for q in missing:
                    q.score = per
                got = round(got + per * len(missing), 1)
            # 卷面满分必须等于各题分值之和
            if p.total_score is None or abs(float(p.total_score) - got) > 0.05:
                p.total_score = got
                adjusted += 1
        print(f"卷面满分对齐：{adjusted} 套")
        if dry:
            session.rollback()   # dry-run：不落库
            print("（dry-run，未提交）")
        else:
            session.commit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
