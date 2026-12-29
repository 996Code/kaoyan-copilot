"""行测考点模块归属修正（幂等，可重复执行）。

问题背景
--------
公考导入时所有行测考点都挂在「判断推理」这一个模块下（12,057 个），
但它们的题目横跨言语理解 / 数量关系 / 资料分析 / 常识判断 / 政治理论：
「增长」「比重」「两期平均数比较」这些明显是资料分析考点，
「实词填空」「语句填空」是言语理解考点。
后果：
  1) 考点页的「模块」下拉只有 1 个选项 —— 等于没有分栏，12,057 个考点
     只能靠搜索框一个一个捞；
  2) 考点统计的 module 维度口径失真（提分地图按模块聚合时全算进判断推理）。

修法
----
题目所属模块是权威口径（题目确实在哪个模块出的），
所以按「该考点挂题最多的题目所属模块」重新归属考点。
一个考点只挂 1 道题时（12,057 个里有 10,681 个如此），
那 1 道题的模块就是唯一依据，结论仍然确定。

只动「行测」这一科：其他科的考点归属是刻意设计的
（会计按章节练习挂、高项按章节挂），不能按题目模块乱拆。

用法：python -m scripts.reassign_kp_modules [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import KnowledgePoint, Module, Question, Subject  # noqa: E402
from app.models.question import question_knowledge_point  # noqa: E402


def dominant_modules(session) -> dict[int, int]:
    """每个考点 → 挂题最多的题目所属模块（票数相同取 module_id 小的，结果稳定）。"""
    rows = session.execute(
        select(
            question_knowledge_point.c.knowledge_point_id.label("kp_id"),
            Question.module_id.label("module_id"),
            func.count().label("n"),
        )
        .join(Question, Question.id == question_knowledge_point.c.question_id)
        .group_by(
            question_knowledge_point.c.knowledge_point_id,
            Question.module_id,
        )
    ).all()
    best: dict[int, tuple[int, int]] = {}
    for kp_id, module_id, n in rows:
        cur = best.get(kp_id)
        if cur is None or (n, -module_id) > (cur[1], -cur[0]):
            best[kp_id] = (module_id, n)
    return {kp_id: module_id for kp_id, (module_id, _n) in best.items()}


def main(dry_run: bool) -> None:
    with SessionLocal() as session:
        xingce = session.scalar(select(Subject).where(Subject.code == "xingce"))
        if xingce is None:
            print("找不到行测科目，退出")
            return
        allowed = {
            m.id for m in session.scalars(
                select(Module).where(Module.subject_id == xingce.id)).all()
        }

        changes: list[tuple[int, int]] = []
        for kp_id, module_id in dominant_modules(session).items():
            if module_id not in allowed:
                continue
            kp = session.get(KnowledgePoint, kp_id)
            if kp is None or kp.module_id == module_id:
                continue
            changes.append((kp_id, module_id))

        print(f"需要迁移的考点：{len(changes)} 个")
        by_pair: dict[tuple[str, str], int] = {}
        for kp_id, module_id in changes:
            kp = session.get(KnowledgePoint, kp_id)
            old = session.get(Module, kp.module_id)
            new = session.get(Module, module_id)
            if old is None or new is None:
                continue
            by_pair[(old.name, new.name)] = by_pair.get((old.name, new.name), 0) + 1
        for (old, new), n in sorted(by_pair.items(), key=lambda kv: -kv[1]):
            print(f"  {old} → {new}：{n} 个")

        if dry_run:
            print("（dry-run，未写库）")
            return
        if not changes:
            print("无需改动")
            return

        for kp_id, module_id in changes:
            kp = session.get(KnowledgePoint, kp_id)
            kp.module_id = module_id
        session.commit()
        print(f"已迁移 {len(changes)} 个考点")

        rows = session.execute(
            select(Module.code, Module.name, func.count(KnowledgePoint.id))
            .join(Subject, Module.subject_id == Subject.id)
            .outerjoin(KnowledgePoint, KnowledgePoint.module_id == Module.id)
            .where(Subject.code == "xingce")
            .group_by(Module.id, Module.code, Module.name)
            .order_by(func.count(KnowledgePoint.id).desc())
        ).all()
        print("迁移后行测考点分布：")
        for code, name, n in rows:
            print(f"  {code}（{name}）：{n}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    main(args.dry_run)
