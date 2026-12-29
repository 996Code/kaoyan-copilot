"""高项主观卷（案例分析 / 论文）的选做语义与分值口径修正。

背景（2026-12-16）：
  高项下午两块的考试语义与「整卷必答」完全不同，库里数据形态也更乱：
    * **论文**：从 N 道候选论文里选 1 道，每道 75 分 → 该块满分 75；
    * **案例分析**：一场考试 3 道大题，每道 25 分 → 该块满分 75。
      2021 起机考分多批次，同一场不同批次题目不同；库里把多个批次/多份回忆版
      合进了同一张卷（2024 上半年一张卷收了 23 条候选记录 → 归并后 6 道大题）。
  导入器原来给每个候选单元都写 75 分（论文对、案例错），卷面满分又按「候选题
  分值之和」给（225 / 1725），于是报告页出现「主观题 225 分 / 卷面满分 150」
  这种自相矛盾的数字。

本脚本（幂等，带 --dry）：
  1. 按候选单元（大题）重算分值：案例每道 25 分、论文每道 75 分；
     单元内多道小问按题面「问题N（X 分）」分配，缺失则均摊；
  2. 分区写 choose_count：
       论文 = 1（考试 2 选 1）；案例 = 3（考试 3 道大题必做）。
       候选数恰好等于要选的数量 → 置 NULL（全做，不出选择器）；
       候选更多 → 写选择器文案（多批次合卷时让考生挑 3 道练）；
  3. 卷面满分 = 75（两块都是）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_choice_papers.py [--dry]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_choice import paper_units  # noqa: E402
from app.models.catalog import Subject  # noqa: E402
from app.models.paper import Paper, PaperSection  # noqa: E402
from app.models.question import Question  # noqa: E402

TRACK = "gaoxiang"
# 各块满分（考试口径）
BLOCK_TOTAL = {"案例分析": 75.0, "论文": 75.0}
# 各块每道候选的分值
UNIT_SCORE = {"案例分析": 25.0, "论文": 75.0}
# 各块要选几道
CHOOSE = {"案例分析": 3, "论文": 1}
UNIT_NAME = {"案例分析": "案例", "论文": "论文"}


def block_of(name: str) -> str | None:
    for b in BLOCK_TOTAL:
        if b in (name or ""):
            return b
    return None


def subq_marks(q: Question) -> list[float]:
    """一题里写明的各小问分值（「问题2（6 分）」「【部题3】（3分）」）。"""
    import re

    pat = re.compile(r"(?:问题|部题)\s*\d*\s*[（(]\s*(\d+(?:\.\d+)?)\s*分")
    blob = (q.stem or "") + "\n" + ((q.raw or {}).get("material") or "")
    return [float(x) for x in pat.findall(blob)]


def assign_unit_scores(unit: dict, target: float, questions: dict[int, Question]) -> bool:
    """把一个候选单元（大题）内各题的分值调整到合计 target。返回是否改动。

    规则：
      * 题面写明了各小问分值（「问题2（6 分)」）→ 用题面分值；
      * 只有部分小问有分值 → 有分值的按题面给，剩下的按差额均摊；
      * 完全没有分值 → 均摊到各题（保留一位小数，最后一题补齐差额）。
    """
    qids = unit["question_ids"]
    if not qids:
        return False
    marks_per_q: dict[int, float] = {}
    for qid in qids:
        q = questions.get(qid)
        if q is None:
            continue
        ms = subq_marks(q)
        if ms:
            marks_per_q[qid] = sum(ms)
    marked_total = sum(marks_per_q.values())

    values: dict[int, float] = {}
    if marks_per_q and len(marks_per_q) == len(qids) and abs(marked_total - target) <= 1.0:
        values = dict(marks_per_q)
    elif marks_per_q and marked_total < target:
        # 部分题面有分值 → 用题面分值，差额均摊给没有分值的题
        values = dict(marks_per_q)
        rest = round(target - marked_total, 1)
        unmarked = [qid for qid in qids if qid not in marks_per_q]
        if unmarked and rest > 0:
            per = round(rest / len(unmarked), 1)
            vals = [per] * len(unmarked)
            vals[-1] = round(rest - per * (len(unmarked) - 1), 1)
            values.update(dict(zip(unmarked, vals)))
        elif not unmarked:
            # 题面分值已超目标 → 按比例缩放到 target
            k = target / marked_total
            values = {qid: round(v * k, 1) for qid, v in marks_per_q.items()}
    else:
        # 无题面分值 → 均摊
        per = round(target / len(qids), 1)
        vals = [per] * len(qids)
        vals[-1] = round(target - per * (len(qids) - 1), 1)
        values = dict(zip(qids, vals))

    changed = False
    for qid, v in values.items():
        q = questions.get(qid)
        if q is None:
            continue
        if abs(float(q.score or 0) - v) >= 0.05:
            q.score = v
            changed = True
    return changed


def main(dry: bool) -> None:
    with SessionLocal() as session:
        sub = session.scalar(select(Subject).where(Subject.track == TRACK))
        if sub is None:
            print("没找到高项科目")
            return
        papers = session.scalars(select(Paper).where(Paper.subject_id == sub.id)).all()
        units_cache: dict[int, dict] = {}

        total_papers = 0
        rescaled = 0
        for p in papers:
            block = block_of(p.name)
            if block is None:
                continue  # 客观卷（综合知识）不参与
            total_papers += 1
            units_by_section = units_cache.get(p.id)
            if units_by_section is None:
                units_by_section = paper_units(session, p.id)
                units_cache[p.id] = units_by_section
            sections = session.scalars(
                select(PaperSection).where(PaperSection.paper_id == p.id)
            ).all()
            target_total = BLOCK_TOTAL[block]
            unit_target = UNIT_SCORE[block]
            choose = CHOOSE[block]
            for sec in sections:
                units = units_by_section.get(sec.id, [])
                if not units:
                    continue
                qids = [qid for u in units for qid in u["question_ids"]]
                questions = {
                    q.id: q
                    for q in session.scalars(select(Question).where(Question.id.in_(qids))).all()
                }
                for u in units:
                    if assign_unit_scores(u, unit_target, questions):
                        rescaled += 1
                name = UNIT_NAME[block]
                if len(units) > choose:
                    sec.choose_count = choose
                    if block == "论文":
                        sec.choice_note = (
                            f"选做：考试时从候选论文中任选 1 道作答（每道 75 分），"
                            f"本题库共收录 {len(units)} 道候选 —— 请选 1 道，"
                            f"该部分满分 {target_total:g} 分。"
                        )
                    else:
                        sec.choice_note = (
                            f"选做：一场考试 3 道大题（每道 {unit_target:g} 分）全部作答，"
                            f"本题库合并了多个批次的题本、共 {len(units)} 道候选 —— "
                            f"请选 {choose} 道练习，该部分满分 {target_total:g} 分。"
                        )
                else:
                    sec.choose_count = None
                    sec.choice_note = (
                        f"本部分共 {len(units)} 道{name}，每道 {unit_target:g} 分，全部作答"
                        f"（该部分满分 {target_total:g} 分）。"
                    )
            if p.total_score is None or abs(float(p.total_score) - target_total) > 0.05:
                p.total_score = target_total

        session.flush()
        print(f"处理主观卷 {total_papers} 套；重算候选分值 {rescaled} 个单元")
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
