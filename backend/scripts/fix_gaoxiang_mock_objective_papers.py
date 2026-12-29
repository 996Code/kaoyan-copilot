"""高项「模拟密卷」综合知识卷：把 gx_mock 里的模拟/章节题挂进可模考的卷。

背景（2026-12-17，体检发现）：
  gx_mock（模拟密卷）模块 379 道单选题，**一道都没挂在卷上** ——
  它们只在「专项练习」的抽题池里出现，学生没法按卷模考。
  按来源分九组：
    * 「《信息系统项目管理师》（上午）押题密卷1~4」177 道 → 4 张卷（59/39/59/20）；
    * 「《信息系统项目管理师》综合知识模拟题1~3」151 道 → 3 张卷（67/62/22）；
    * 「2025年5月信息系统项目管理师选择题」42 道 + 「2023年11月…」9 道 → 2 张卷。

考试口径：综合知识 75 道 × 1 分 = 75 分，150 分钟。
  某卷题数不足 75 → 题目数就是卷面题数（卷卡会显示「源卷收录不全」）。

与真题重复的题（指纹相同）不进模拟卷 —— 学生练的是「没做过的新题」，
重复题会让他以为自己做对了。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_mock_objective_papers.py [--dry]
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
    purge_exam_records_for_paper,
    purge_exam_records_for_questions,
)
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

TRACK = "gaoxiang"
MODULE_CODE = "gx_mock"
BLOCK = "综合知识"
BLOCK_TOTAL = 75.0
DURATION = 150

# 题目的 raw.module（来源卷名）→ 模拟卷名
_PAPER_RULES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^《信息系统项目管理师》（上午）押题密卷(\d)$"), "押题密卷{}"),
    (re.compile(r"^《信息系统项目管理师》综合知识模拟题(\d)$"), "综合知识模拟题{}"),
    (re.compile(r"^2025年5月信息系统项目管理师选择题$"), "2025年5月选择题"),
    (re.compile(r"^2023年11月信息系统项目管理师$"), "2023年11月选择题"),
]
# 模拟卷名（跟真题卷区分：真题卷是「<期次> 综合知识」）
PAPER_NAME = "{} " + BLOCK

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """指纹：去空白 + NFKC + 去标点（与 dedupe 脚本同一套口径）。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "", t)
    t = re.sub(r"[()（）]", "", t)
    return _PUNCT.sub("", t).lower()


def paper_name_for(raw: dict) -> str | None:
    """题目来源 → 模拟卷名；不是模拟卷返回 None。

    来源卷名可能落在 raw.term 或 raw.module 上（上游两种写法混用）：
      * 押题密卷：term = 「《信息系统项目管理师》（上午）押题密卷3」，
        module = 「模拟密卷」；
      * 综合知识模拟题：term = 「章节练习」，
        module = 「《信息系统项目管理师》综合知识模拟题1」。
    """
    for field in ("term", "module"):
        m = (raw.get(field) or "").strip()
        for pat, tpl in _PAPER_RULES:
            mm = pat.match(m)
            if mm:
                src = tpl.format(*mm.groups()) if "{}" in tpl else tpl
                return PAPER_NAME.format(src)
    return None


def _year_of(name: str) -> int:
    """模拟卷名里的年份（没有年份的模拟卷统一挂 2026 —— 它们是练习材料）。"""
    m = re.search(r"(20\d{2})", name or "")
    return int(m.group(1)) if m else 2026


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
            print("没找到模拟密卷模块")
            return

        # 真题卷上已有的题指纹（模拟卷里重复的题剔掉）
        real_mod = session.scalar(
            select(Module).where(
                Module.subject_id == subject.id, Module.code == "gx_real"
            )
        )
        real_fps: set[str] = set()
        if real_mod is not None:
            real_sec_ids = list(
                session.scalars(
                    select(PaperSection.id).where(PaperSection.module_id == real_mod.id)
                ).all()
            )
            if real_sec_ids:
                for (stem,) in session.execute(
                    select(Question.stem)
                    .join(PaperQuestion, PaperQuestion.question_id == Question.id)
                    .where(PaperQuestion.section_id.in_(real_sec_ids))
                ).all():
                    real_fps.add(fingerprint(stem or ""))

        qs = session.scalars(select(Question).where(Question.module_id == mod.id)).all()
        buckets: dict[str, list[Question]] = defaultdict(list)
        skipped: list[int] = []
        for q in qs:
            name = paper_name_for(q.raw or {})
            if not name:
                continue
            if fingerprint(q.stem or "") in real_fps:
                # 与真题卷上的题重复 → 这份模拟题是真题的副本，删掉
                # （留着会在「专项练习」里抽到，学生等于把真题做两遍）
                skipped.append(q.id)
                continue
            buckets[name].append(q)

        total_q = 0
        built = 0
        # 先删与真题重复的副本（连带作答/缓存/模考记录）
        if skipped:
            purge_exam_records_for_questions(session, skipped)
            session.execute(delete(AiCache).where(AiCache.question_id.in_(skipped)))
            session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(skipped)))
            session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(skipped)))
            session.execute(delete(Question).where(Question.id.in_(skipped)))
            session.flush()
        for name in sorted(buckets):
            items = sorted(buckets[name], key=lambda x: (x.number or 0, x.id))
            paper = session.scalar(
                select(Paper).where(
                    Paper.subject_id == subject.id,
                    Paper.source == "ruankao",
                    Paper.name == name,
                )
            )
            if paper is None:
                paper = Paper(
                    name=name,
                    year=_year_of(name),
                    subject_id=subject.id,
                    duration_minutes=DURATION,
                    total_score=BLOCK_TOTAL,
                    source="ruankao",
                )
                session.add(paper)
                session.flush()
                sec = PaperSection(
                    paper_id=paper.id,
                    module_id=mod.id,
                    name=BLOCK,
                    sort=1,
                    instructions="单项选择题，每题 1 分。从 A/B/C/D 中选择最恰当的一项。",
                )
                session.add(sec)
                session.flush()
            sec = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if sec is None:
                continue

            # ---- 整卷换代 → 这张卷上的模考记录全部作废 ----
            purge_exam_records_for_paper(session, paper.id)

            old_qids = [
                r[0]
                for r in session.execute(
                    select(PaperQuestion.question_id).where(
                        PaperQuestion.section_id == sec.id
                    )
                ).all()
            ]
            if old_qids:
                purge_exam_records_for_questions(session, old_qids)
                session.execute(delete(AiCache).where(AiCache.question_id.in_(old_qids)))
                session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(old_qids)))
                # 只**解挂**，不删题 —— 同一批题要重新挂回卷里（删了再插会撞外键）
                session.execute(delete(PaperQuestion).where(PaperQuestion.section_id == sec.id))
            session.flush()

            for sort_i, q in enumerate(items):
                session.add(
                    PaperQuestion(
                        question_id=q.id, section_id=sec.id, sort=sort_i, group_id=None
                    )
                )
            total_q += len(items)
            built += 1
            print(f"  {name}: {len(items)} 道")

        session.flush()
        print(
            f"重建模拟综合知识卷 {built} 套：{total_q} 道题"
            f"（删除与真题重复 {len(skipped)} 道）"
        )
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
