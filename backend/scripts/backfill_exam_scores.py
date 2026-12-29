"""回填历史模考记录的分母口径（幂等，可重复跑）。

背景（2026-12-17 自审发现）
--------------------------
交卷时只写了 `objective_score / objective_total`；主观题的分母
（`subjective_score / subjective_total`）要等后台 AI 批改才落库。于是：

  * **纯主观卷**（高项案例分析 75 分，卷里一道客观题都没有）→ `objective_total = 0`
    → 首页/模考记录/报告页显示成无意义的「客观题得分 0 / 0」；
  * 没作答的主观题 → 分母也是空 → 报告页「主观题 AI 评分 0 / —」。

口径（与 `app/core/auto_grade.py` 的 `subjective_scope` 完全一致）
--------------------------------------------------------------
  * 客观题满分 = 本次生效候选里**客观题**的分值之和；
  * 主观题满分 = 本次生效候选里**可批改主观题**的分值之和（高项案例 = 75）；
  * 主观题得分 = 这些题里**已批分**的之和（未批记 0）。

不改动 `objective_score` 与已定档的 `grading_status`（那是判分的事实，不该被脚本改写）；
但 `grading_status='none'` 却已有批分成绩的**历史遗留不一致**会顺手修正（见下）。

用法（backend 目录）：
  .venv/bin/python -I scripts/backfill_exam_scores.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.auto_grade import subjective_scope  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.core.grading_objective import is_objective  # noqa: E402
from app.core.paper_choice import effective_question_ids  # noqa: E402
from app.core.scores import sum_scores  # noqa: E402
from app.models import AnswerRecord, ExamRecord, Question  # noqa: E402


def main(dry: bool) -> None:
    with SessionLocal() as session:
        recs = session.scalars(
            select(ExamRecord).where(ExamRecord.status == "submitted").order_by(ExamRecord.id)
        ).all()
        changed = 0
        for rec in recs:
            from app.core.auto_grade import _paper_questions  # 局部导入，避免顶层循环引用

            all_qs = _paper_questions(session, rec.paper_id)
            allowed = effective_question_ids(session, rec)
            questions = [q for q in all_qs if q.id in allowed] if allowed else all_qs

            obj_total = sum_scores(
                float(q.score or 0) for q in questions if is_objective(q.qtype)
            )
            scope = subjective_scope(session, rec)
            sub_total = sum_scores(float(q.score or 0) for q in scope)
            rows = {
                r.question_id: r
                for r in session.scalars(
                    select(AnswerRecord).where(AnswerRecord.exam_id == rec.id)
                ).all()
            }
            sub_score = sum_scores(
                rows[q.id].score for q in scope if q.id in rows
            )

            before = (
                float(rec.objective_total) if rec.objective_total is not None else None,
                float(rec.subjective_total) if rec.subjective_total is not None else None,
                float(rec.subjective_score) if rec.subjective_score is not None else None,
                rec.grading_status,
            )
            after = (obj_total, sub_total, sub_score)
            # 历史遗留：卷里已有批分成绩但状态还是 none（早期批改路径没回写状态）
            # → 状态与分数自相矛盾，报告页会显示「未批改」却又显示分数。顺手修正。
            status = rec.grading_status
            if status == "none" and sub_score > 0:
                graded_cnt = sum(1 for q in scope if q.id in rows and rows[q.id].score is not None)
                status = "done" if graded_cnt >= len(scope) else "partial"
            if before != after or status != before[3]:
                changed += 1
                print(
                    f"  exam {rec.id}（paper {rec.paper_id}）: "
                    f"客观满分 {before[0]} → {after[0]}，"
                    f"主观满分 {before[1]} → {after[1]}，"
                    f"主观得分 {before[2]} → {after[2]}，"
                    f"批改状态 {before[3]} → {status}"
                )
                if not dry:
                    rec.objective_total = after[0]
                    rec.subjective_total = after[1]
                    rec.subjective_score = after[2]
                    rec.grading_status = status
        if dry:
            print(f"（dry-run）将更新 {changed} 条记录")
            return
        session.commit()
        print(f"已更新 {changed} 条模考记录")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
