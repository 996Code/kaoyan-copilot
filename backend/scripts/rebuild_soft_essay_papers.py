"""软考四科「论文」卷重建：清泄题 + 清残渣 + 重建题面。

背景（2026-12-21）
------------------
软考论文（每篇 75 分、任选 1 题）的上游数据有两个问题：

  1. **题干里混着「写作要点」**（分析师 23/72、网络 2/37）：
     题面直接写「写作要点：1. 概要叙述你参与… 2. …」—— 这就是答案提纲，
     学生点开就等于拿到提纲，论文训练的意义全没了；
  2. **题干里混着「来源URL」段**（分析师 3/72）：溯源链接，不是题目内容；
  3. **参考答案里有检索残渣**「【turn0search1】」（分析师 36 处）—— LLM 检索留下的。

本脚本（幂等，带 --dry）：
  * 题干去掉「写作要点」「来源URL」两段；
  * 参考答案去掉检索残渣；
  * 题面里若只剩标题（题干被上游清空了），保留标题即可（正文空着也不影响）。

用法（backend 目录）：
    .venv/bin/python -I scripts/rebuild_soft_essay_papers.py [--dry] [--only analyst]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.rubric_store import attach_rubric  # noqa: E402
from app.core.soft_case_parse import clean_essay_prompt  # noqa: E402
from app.core.soft_exam import (  # noqa: E402
    BLOCK_ESSAY,
    ESSAY_BLOCK_TOTAL,
    ESSAY_CHOOSE,
    ESSAY_DURATION,
    ESSAY_UNIT_SCORE,
    SUBJECTS,
    clean_answer,
    sanitize_text,
    strip_citations,
    year_of,
)
from app.models import Module, Paper, PaperQuestion, PaperSection, Question, Subject  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
_RAW = _ROOT / "data/raw/ruankao/data"
_FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load_bank(code: str, bank: str) -> dict:
    raw = _RAW / bank
    p = raw if raw.exists() else _FIXTURES / f"ruankao_{code}.json"
    if not p.exists():
        raise SystemExit(f"题库缺失：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def main(only: str | None, dry: bool) -> None:
    targets = [s for s in SUBJECTS if not only or s.code == only]
    if not targets:
        raise SystemExit(f"未知科目：{only}")
    with SessionLocal() as session:
        for sub in targets:
            print(f"\n=== 清洗 {sub.name}（{sub.code}）论文 ===")
            subject = session.scalar(select(Subject).where(Subject.code == sub.code))
            if subject is None:
                print(f"  科目 {sub.code} 不存在，跳过")
                continue
            essay_mod = session.scalar(
                select(Module).where(
                    Module.subject_id == subject.id, Module.code == f"{sub.prefix}essay"
                )
            )
            if essay_mod is None:
                print(f"  模块 {sub.prefix}essay 不存在，跳过")
                continue
            qs = session.scalars(
                select(Question).where(
                    Question.module_id == essay_mod.id, Question.qtype == "essay"
                )
            ).all()
            by_src = {q.source_note: q for q in qs}

            bank = load_bank(sub.code, sub.bank)
            essays = [
                e for e in (bank.get("essays") or []) if e.get("sourceType") == "real"
            ]
            by_term: dict[str, list] = defaultdict(list)
            for e in essays:
                by_term[e.get("term") or ""].append(e)

            n_stem = n_ans = n_missing = 0
            for e in essays:
                src = f"ruankao:{sub.code}:{e['id']}"
                q = by_src.get(src)
                if q is None:
                    n_missing += 1
                    continue
                title = (e.get("title") or "").strip()
                # 题干 = 标题 + 正文；正文去掉「写作要点」「来源URL」段，
                # 顺带剥掉上游的关键词残渣行与「试题N」「问题：N.M」标记。
                body = clean_essay_prompt(e.get("prompt") or "", title)
                prompt = f"{title}\n\n{body}" if (title and body) else (title or body)
                clean_prompt = sanitize_text(prompt)
                if clean_prompt != (q.stem or ""):
                    q.stem = clean_prompt
                    n_stem += 1
                clean_ans = clean_answer(strip_citations(e.get("writingPoints") or ""))
                if clean_ans and clean_ans != (q.answer or ""):
                    q.answer = clean_ans
                    n_ans += 1
                raw = dict(q.raw or {})
                raw["term"] = e.get("term")
                # 评分细则（逐条采分点）按「题面+答案+满分」指纹从 fixture 回填
                # （`scripts/fixtures/soft_rubrics.json`）—— 论文题面被清洗过
                # （去写作要点/来源URL）后指纹才会变，所以必须在这里回填。
                raw = attach_rubric(
                    raw, q.stem or "", q.answer or "", q.score, kind="soft"
                )
                q.raw = raw

            # 论文卷：每期次一张，N 选 1，卷面满分 75
            for term, lst in sorted(by_term.items()):
                pname = f"{term} {BLOCK_ESSAY}"
                paper = session.scalar(
                    select(Paper).where(
                        Paper.subject_id == subject.id, Paper.name == pname
                    )
                )
                if paper is None:
                    paper = Paper(
                        name=pname,
                        year=year_of(term) or 0,
                        subject_id=subject.id,
                        duration_minutes=ESSAY_DURATION,
                        total_score=ESSAY_BLOCK_TOTAL,
                        source="ruankao",
                    )
                    session.add(paper)
                    session.flush()
                sec = session.scalar(
                    select(PaperSection).where(PaperSection.paper_id == paper.id)
                )
                if sec is None:
                    sec = PaperSection(
                        paper_id=paper.id,
                        module_id=essay_mod.id,
                        name=BLOCK_ESSAY,
                        sort=1,
                    )
                    session.add(sec)
                    session.flush()
                sec.name = BLOCK_ESSAY
                sec.module_id = essay_mod.id
                sec.choose_count = ESSAY_CHOOSE
                sec.choice_note = (
                    f"真题是任选 1 道论文作答（每道 {ESSAY_UNIT_SCORE:g} 分，本部分满分 "
                    f"{ESSAY_BLOCK_TOTAL:g} 分）；本题库共收录 {len(lst)} 道候选，"
                    f"按考试规则任选其一作答。"
                )
                if paper.total_score is None or abs(float(paper.total_score) - ESSAY_BLOCK_TOTAL) > 0.05:
                    paper.total_score = ESSAY_BLOCK_TOTAL
                paper.duration_minutes = ESSAY_DURATION
            session.flush()
            print(f"  题干改写 {n_stem} · 答案清洗 {n_ans} · 未匹配 {n_missing}")
            if dry:
                session.rollback()
                print("  （dry-run，未提交）")
            else:
                session.commit()
                print("  已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only", default=None, choices=sorted(s.code for s in SUBJECTS))
    args = ap.parse_args()
    main(args.only, args.dry)
