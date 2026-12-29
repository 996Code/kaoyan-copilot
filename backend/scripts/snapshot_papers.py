"""数据快照：把「学生看得见的四维」抓成 JSON，用于「改前 vs 改后」对拍。

四个维度
--------
1. **题目集合**：每份卷里的每一道题（题干指纹 + 空位角色 + 选项文字集合）
2. **答案**：每道题的答案字母（判分口径）
3. **选项**：每道题的选项文字集合（忽略顺序；选项被 OCR 改写会露出来）
4. **题号**：卷内题号分布（原卷题号 → 学生看到的序号）

用法（backend 目录）：
    .venv/bin/python -I scripts/snapshot_papers.py --out ../data/snapshots/before.json
    .venv/bin/python -I scripts/snapshot_papers.py --out ../data/snapshots/after.json
    .venv/bin/python -I scripts/snapshot_papers.py --diff ../data/snapshots/before.json \
        ../data/snapshots/after.json

快照落在 `data/snapshots/`（**不入 git**，见 .gitignore）——
它是「本地开发期的对照物」，不是产品数据。

口径说明
--------
* 题干指纹：与 `rebuild_gaoxiang_objective_papers.py` 同源，但**区分空位角色**
  （「（ ）」→ ◻，「（不作答）」→ ⊘）—— 一道大题的两个空题面只差空位角色，
  不区分就会把它们并成一道，看不出「删掉了一道」。
* 选项按**文字集合**比（忽略顺序）—— 不同源的同一道题选项顺序可能不同。
* 题号：卷内 `Question.number`（原卷题号）+ `PaperQuestion.sort`（卷内序号）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

# 与 `app/core/gaoxiang_multiblank.py` 的空位判定一致
PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-∶﹕]")


def fingerprint(text: str) -> str:
    """题干归一化指纹（**区分空位角色**）。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*不作答\s*[)）]", "⊘", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    t = PUNCT.sub("", t)
    return t.lower()


def opt_set(options) -> list[str]:
    """选项文字集合（指纹化，按字典序 → 忽略顺序）。"""
    return sorted(fingerprint(str(o.get("text") or "")) for o in (options or []))


def _num(v):
    """题号可能是 Decimal / None → 统一成 int / None（JSON 可序列化）。"""
    if v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return str(v)


def collect(track: str, subject_code: str | None = None) -> dict:
    """一个考试域的快照。

    **按 track 取全部科目** —— 软考五个科目（高项 / 分析师 / 架构师 / 网规师 /
    规管师）共用 `track='gaoxiang'`，只取第一个科目会漏掉四科。

    `subject_code` 可再收窄到单个科目（`gaoxiang` 轨里要单独盯高项时用）。
    """
    out: dict = {"papers": {}, "questions": {}}
    with SessionLocal() as session:
        subjects = session.scalars(
            select(Subject).where(Subject.track == track)
        ).all()
        if subject_code:
            subjects = [s for s in subjects if s.code == subject_code]
        if not subjects:
            return out
        subject_ids = [s.id for s in subjects]
        mod_ids = list(
            session.scalars(
                select(Module.id).where(Module.subject_id.in_(subject_ids))
            ).all()
        )
        # 全部客观题（题库级）：孤儿题也在内
        for q in session.scalars(
            select(Question).where(Question.module_id.in_(mod_ids))
        ).all():
            out["questions"][str(q.id)] = {
                "fp": fingerprint(q.stem or ""),
                "ans": q.answer,
                "opts": opt_set(q.options),
                "number": _num(q.number),
                "source_note": q.source_note,
                "stem_head": (q.stem or "")[:80],
            }
        # 卷 → 题
        rows = session.execute(
            select(Paper, PaperSection, PaperQuestion, Question)
            .join(PaperSection, PaperSection.paper_id == Paper.id)
            .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
            .join(Question, Question.id == PaperQuestion.question_id)
            .where(Paper.subject_id.in_(subject_ids))
            .order_by(Paper.id, PaperQuestion.sort)
        ).all()
        for paper, _sec, pq, q in rows:
            # **按 paper.id 归档，不按卷名** —— 软考五个科目的真题卷同名
            # （网规师 / 架构师 / 规管师都叫「2017年下半年 综合知识」），
            # 按卷名归档会把**不同科目的卷**并成一份 → 同卷重复题的统计会虚高。
            entry = out["papers"].setdefault(
                f"{paper.id}·{paper.name or ''}",
                {
                    "id": paper.id,
                    "subject_id": paper.subject_id,
                    "name": paper.name or "",
                    "total_score": _num(paper.total_score),
                    "items": [],
                },
            )
            entry["items"].append(
                {
                    "qid": q.id,
                    "sort": pq.sort,
                    "number": _num(q.number),
                    "fp": fingerprint(q.stem or ""),
                    "ans": q.answer,
                    "opts": opt_set(q.options),
                    "source_note": q.source_note,
                }
            )
    return out


def diff(before: dict, after: dict) -> int:
    """对拍两个快照，打印差异，返回差异条数。"""
    n = 0
    bp, ap = before.get("papers", {}), after.get("papers", {})
    for name in sorted(set(bp) | set(ap)):
        b = bp.get(name)
        a = ap.get(name)
        if b is None:
            print(f"[{name}] 改后新增卷（{len(a['items'])} 题）")
            n += len(a["items"])
            continue
        if a is None:
            print(f"[{name}] 改后删掉整卷（改前 {len(b['items'])} 题）")
            n += len(b["items"])
            continue
        bmap = {i["qid"]: i for i in b["items"]}
        amap = {i["qid"]: i for i in a["items"]}
        for qid in sorted(set(bmap) | set(amap)):
            bi, ai = bmap.get(qid), amap.get(qid)
            if bi is None:
                print(f"[{name}] 新增题 id={qid} no={ai['number']} ans={ai['ans']}")
                n += 1
                continue
            if ai is None:
                print(f"[{name}] 删掉题 id={qid} no={bi['number']} ans={bi['ans']} src={bi['source_note']}")
                n += 1
                continue
            if bi["fp"] != ai["fp"]:
                print(f"[{name}] id={qid} 题面变了")
                n += 1
            if bi["ans"] != ai["ans"]:
                print(f"[{name}] id={qid} no={ai['number']} 答案 {bi['ans']} → {ai['ans']}")
                n += 1
            if bi["opts"] != ai["opts"]:
                print(f"[{name}] id={qid} no={ai['number']} 选项变了")
                n += 1
            if bi["number"] != ai["number"]:
                print(f"[{name}] id={qid} 题号 {bi['number']} → {ai['number']}")
                n += 1
            if bi["sort"] != ai["sort"]:
                print(f"[{name}] id={qid} 卷内序号 {bi['sort']} → {ai['sort']}")
                n += 1
    # 题库级（孤儿题）
    bq, aq = before.get("questions", {}), after.get("questions", {})
    for qid in sorted(set(bq) | set(aq)):
        bi, ai = bq.get(qid), aq.get(qid)
        if bi is None:
            print(f"[题库] 新增题 id={qid} src={ai['source_note']}")
            n += 1
            continue
        if ai is None:
            print(f"[题库] 删掉题 id={qid} src={bi['source_note']}")
            n += 1
            continue
        for dim in ("fp", "ans", "opts", "number"):
            if bi[dim] != ai[dim]:
                print(f"[题库] id={qid} {dim} 变了：{bi[dim]!r} → {ai[dim]!r}")
                n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", default="gaoxiang", help="考试域（gaoxiang / kaoyan / …）")
    ap.add_argument("--subject", help="只取某个科目（如 gaoxiang / analyst / network）")
    ap.add_argument("--out", help="快照输出路径")
    ap.add_argument("--diff", nargs=2, help="对拍两个快照文件")
    args = ap.parse_args()

    if args.diff:
        before = json.loads(Path(args.diff[0]).read_text(encoding="utf-8"))
        after = json.loads(Path(args.diff[1]).read_text(encoding="utf-8"))
        n = diff(before, after)
        print(f"\n差异 {n} 处")
        raise SystemExit(0 if n == 0 else 1)

    snap = collect(args.track, args.subject)
    if args.out:
        p = Path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        nq = sum(len(v["items"]) for v in snap["papers"].values())
        print(f"已写 {p}（{len(snap['papers'])} 卷 · 卷内 {nq} 题 · 题库 {len(snap['questions'])} 题）")
    else:
        print(json.dumps(snap, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
