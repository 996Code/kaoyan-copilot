"""一次性回滚：撤销 2026-12-21 13:40 之后 import_gaoxiang.py 误跑产生的数据。

背景（2026-12-21）
------------------
`import_gaoxiang.py` 是**引导脚本**（建科目/模块/考点 + 从 itpm.json 灌题），
而客观卷的真正所有者是 `rebuild_gaoxiang_objective_papers.py`（聚类去重 +
补缺题 + 裁决表），案例/论文卷的所有者是 `fix_gaoxiang_case_papers.py` /
`fix_gaoxiang_essay_papers.py`。

在**已完整跑过整条流水线**的库上再跑一次 import_gaoxiang.py，会：
  * 重建 223 道客观题（rebuild 已用 `gx:` 前缀收录过同一道题）→ 全是孤儿；
  * 重建 231 道案例子题 + 120 个案例组（fix 脚本已建过）→ 与卷里的题重复；
  * 重建 64 道论文题（fix 脚本已建过）；
  * 额外合并 150 道 extra 题到**两张新建的平行卷**（"2024年上半年 综合知识"
    "2025年上半年 综合知识"）—— rebuild 的口径是 2024上→第1批次 / 2025上→第2批次，
    于是同一场考试出现两套卷。

本脚本按 created_at 精确回滚这些行（本地开发库，无用户作答引用它们）。

用法（backend 目录）：.venv/bin/python -I scripts/rollback_gaoxiang_import_20261221.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AiCache,
    AnswerRecord,
    FavoriteQuestion,
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
    ReviewCard,
    Subject,
    WrongItem,
    question_knowledge_point,
)

# 误跑窗口：13:40（北京时间）之后创建的题/组/卷
CUT_UTC = datetime(2026, 12, 21, 5, 40, tzinfo=timezone.utc)


def main(dry: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == "gaoxiang"))
        if subject is None:
            print("没找到高项科目")
            return
        mod_ids = list(
            session.scalars(select(Module.id).where(Module.subject_id == subject.id)).all()
        )

        # ---- 1) 新建的卷（含其分区与卷内挂接）----
        papers = session.execute(
            select(Paper.id, Paper.name).where(
                Paper.subject_id == subject.id, Paper.created_at > CUT_UTC
            )
        ).all()
        pids = [p[0] for p in papers]
        sec_ids = []
        if pids:
            sec_ids = list(
                session.scalars(
                    select(PaperSection.id).where(PaperSection.paper_id.in_(pids))
                ).all()
            )
        print(f"待删卷 {len(pids)}：{[p[1] for p in papers]}")

        # ---- 2) 新建的题 ----
        qrows = session.execute(
            select(Question.id, Question.source_note)
            .where(Question.module_id.in_(mod_ids), Question.created_at > CUT_UTC)
        ).all()
        qids = [r[0] for r in qrows]
        print(f"待删题 {len(qids)}")

        # ---- 3) 新建的题组 ----
        gids = list(
            session.scalars(
                select(QuestionGroup.id)
                .join(Module, QuestionGroup.module_id == Module.id)
                .where(Module.subject_id == subject.id, QuestionGroup.created_at > CUT_UTC)
            ).all()
        )
        print(f"待删题组 {len(gids)}")

        if dry:
            print("（dry-run，未提交）")
            return

        # ---- 依赖清理（顺序：缓存/作答/错题/收藏/复习卡 → 关联表 → 题 → 组 → 卷）----
        if qids:
            session.execute(delete(AiCache).where(AiCache.question_id.in_(qids)))
            session.execute(delete(AnswerRecord).where(AnswerRecord.question_id.in_(qids)))
            session.execute(delete(WrongItem).where(WrongItem.question_id.in_(qids)))
            session.execute(delete(FavoriteQuestion).where(FavoriteQuestion.question_id.in_(qids)))
            card_ids = list(
                session.scalars(
                    select(ReviewCard.id).where(
                        ReviewCard.card_type == "wrong_question",
                        ReviewCard.ref_id.in_(qids),
                    )
                ).all()
            )
            if card_ids:
                session.execute(delete(ReviewLog).where(ReviewLog.card_id.in_(card_ids)))
                session.execute(delete(ReviewCard).where(ReviewCard.id.in_(card_ids)))
            session.execute(
                question_knowledge_point.delete().where(
                    question_knowledge_point.c.question_id.in_(qids)
                )
            )
            session.execute(delete(PaperQuestion).where(PaperQuestion.question_id.in_(qids)))
            session.execute(delete(Question).where(Question.id.in_(qids)))
        if gids:
            session.execute(delete(QuestionGroup).where(QuestionGroup.id.in_(gids)))
        if sec_ids:
            session.execute(delete(PaperQuestion).where(PaperQuestion.section_id.in_(sec_ids)))
            session.execute(delete(PaperSection).where(PaperSection.id.in_(sec_ids)))
        if pids:
            session.execute(delete(Paper).where(Paper.id.in_(pids)))

        session.commit()
        print("已回滚 ✅")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    main(ap.parse_args().dry)
