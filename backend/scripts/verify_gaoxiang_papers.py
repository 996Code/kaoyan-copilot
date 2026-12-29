"""高项案例/论文重建后的回归体检（本地开发用）。

检查项：
  1. 案例分析：每道大题的小问分值之和 == 25.0，卷面满分 == 75；
  2. 论文：每道 75 分，卷面满分 == 75；
  3. 没有「答案缺失」的小问（上游本来就没有的 7 个除外）；
  4. 其他三域（考研/会计/公考）不受影响：分区数、卷数、题数、孤儿作答记录。

用法（backend 目录）：.venv/bin/python -I scripts/verify_gaoxiang_papers.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, text  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AnswerRecord,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
    Subject,
)

# 上游确实没有答案的小问（md/题库都没有）：只能靠 LLM 补的采分点框架
ALLOW_NO_ANSWER = {
    ("2021年上半年", "试题三", "问题2"),
    ("2021年上半年", "试题三", "问题3"),
    ("2025年上半年", "试题二", "问题1"),
    ("2025年上半年", "试题二", "问题2"),
    ("2025年上半年", "试题二", "问题3"),
    ("2026年上半年 第二批次", "试题1", "问题2"),
    ("2026年上半年 第二批次", "试题2", "问题1"),
}

UNIT_SCORE = 25.0
BLOCK_TOTAL = 75.0


def main() -> None:
    problems: list[str] = []
    with SessionLocal() as s:
        subject = s.scalar(select(Subject).where(Subject.track == "gaoxiang"))
        print(f"高项科目 id={subject.id} name={subject.name}")

        for mod_name, unit, block in (
            ("案例分析", UNIT_SCORE, BLOCK_TOTAL),
            ("论文写作", 75.0, BLOCK_TOTAL),
        ):
            mod = s.scalar(
                select(Module).where(Module.subject_id == subject.id, Module.name == mod_name)
            )
            if mod is None:
                problems.append(f"找不到模块 {mod_name}")
                continue
            secs = s.scalars(
                select(PaperSection).where(PaperSection.module_id == mod.id)
            ).all()
            print(f"\n=== {mod_name}：{len(secs)} 个分区 ===")
            for sec in secs:
                paper = s.get(Paper, sec.paper_id)
                qids = s.scalars(
                    select(PaperQuestion.question_id).where(
                        PaperQuestion.section_id == sec.id
                    )
                ).all()
                rows = s.execute(
                    select(Question.group_id, Question.score, Question.answer, Question.source_note)
                    .where(Question.id.in_(qids))
                ).all() if qids else []
                # 按题组聚合（无题组 = 单题单元）
                per_group: dict[object, list] = {}
                for gid, score, ans, note in rows:
                    per_group.setdefault(gid, []).append((score, ans, note))
                if mod_name == "案例分析":
                    for gid, items in per_group.items():
                        total = round(sum(float(sc or 0) for sc, _, _ in items), 2)
                        if abs(total - unit) > 0.01:
                            problems.append(
                                f"{paper.name} 题组 {gid} 小问分值合计 {total} ≠ {unit}"
                            )
                for sc, ans, note in [(r[1], r[2], r[3]) for r in rows]:
                    if not (ans or "").strip():
                        key = _key_of(note)
                        if key not in ALLOW_NO_ANSWER:
                            problems.append(f"{paper.name} {note} 没有参考答案")
                total_score = float(paper.total_score or 0)
                if abs(total_score - block) > 0.01:
                    problems.append(
                        f"{paper.name} 卷面满分 {total_score} ≠ {block}"
                    )
            print(f"  检查完毕：{len(secs)} 个分区")

        # ---- 其他三域不受影响 ----
        print("\n=== 全库概览 ===")
        counts = s.execute(
            text(
                """
                select sb.track,
                       count(distinct p.id) as papers,
                       count(distinct ps.id) as sections,
                       count(distinct pq.question_id) as questions
                from subjects sb
                left join papers p on p.subject_id = sb.id
                left join paper_sections ps on ps.paper_id = p.id
                left join paper_questions pq on pq.section_id = ps.id
                group by sb.track order by sb.track
                """
            )
        ).all()
        for track, papers, sections, questions in counts:
            print(f"  {track:10s} 卷 {papers:5d}  分区 {sections:5d}  题 {questions:6d}")

        cc = Counter()
        for c, in s.execute(
            text("select choose_count from paper_sections where choose_count is not null")
        ):
            cc[c] += 1
        print(f"  带 choose_count 的分区：{dict(cc)}")

        orphans = s.scalar(
            text(
                """
                select count(*) from answer_records ar
                left join questions q on q.id = ar.question_id
                where q.id is null
                """
            )
        )
        print(f"  孤儿作答记录：{orphans}")
        if orphans:
            problems.append(f"孤儿作答记录 {orphans} 条")

        # 孤儿题组（高项域口径）：高项的题组必须挂着题目
        # （公考域的「材料题组」是另一套设计——材料直接挂在 paper_questions 上，
        #   本来就没有独立 question 行，所以只查高项域）
        orphan_groups = s.scalar(
            text(
                """
                select count(*) from question_groups g
                join modules m on m.id=g.module_id
                join subjects sb on sb.id=m.subject_id
                left join questions q on q.group_id=g.id
                where q.id is null and sb.track='gaoxiang'
                """
            )
        )
        print(f"  高项孤儿题组：{orphan_groups}")
        if orphan_groups:
            problems.append(f"高项孤儿题组 {orphan_groups} 个")

    print()
    if problems:
        print(f"❌ 发现 {len(problems)} 个问题：")
        for p in problems[:40]:
            print("  -", p)
    else:
        print("✅ 全部检查通过")


def _key_of(source_note: str | None) -> tuple[str, str, str]:
    """'ruankao:2018年下半年:1:2' → ('2018年下半年', '试题1', '问题2')"""
    parts = (source_note or "").split(":")
    if len(parts) < 4 or parts[0] != "ruankao":
        return ("", "", source_note or "")
    term = parts[1]
    gi, si = parts[2], parts[3]
    title = f"试题{gi}"
    label = f"问题{si}"
    return (term, title, label)


if __name__ == "__main__":
    main()
