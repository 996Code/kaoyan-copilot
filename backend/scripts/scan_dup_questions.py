"""扫描库里「同一份卷里出现同一道题」的重复（上游重复导入 / 别场混编）。

症状：某个 term 的卷里，第 N 题的题面与第 M 题完全相同（只差空位编号），
     或者卷内题号与题号标记对不上。上游 PDF 抽取的存量题 + 另一份同名素材
     合并时，会把同一道题写两遍。

用法（backend 目录）：
    .venv/bin/python -I scripts/scan_dup_questions.py            # 扫描 + 打印
    .venv/bin/python -I scripts/scan_dup_questions.py --fix      # 直接删冗余的那份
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
from app.models import Paper, PaperQuestion, PaperSection, Question  # noqa: E402

# 题面里的空位标记：（12）/(12) 统一抹平；多空题同一段题面在所选科目里合法
_BLANK = re.compile(r"[（(]\s*\d{1,3}\s*[）)]")
_WS = re.compile(r"\s+")


def norm_stem(text: str | None) -> str:
    """归一化题面：抹掉空位编号 + 所有空白（PDF 抽取的题面里换行/全角空格很脏）。"""
    t = _BLANK.sub("（ ）", text or "")
    t = _WS.sub("", t)
    return t


def norm_options(raw) -> str:
    if isinstance(raw, list):
        parts = []
        for o in raw:
            if isinstance(o, dict):
                parts.append(f"{o.get('key', '')}={_WS.sub('', str(o.get('text', '')))}")
        return "|".join(parts)
    if isinstance(raw, dict):
        return "|".join(f"{k}={_WS.sub('', str(v))}" for k, v in sorted(raw.items()))
    return _WS.sub("", str(raw or ""))


def collect(s):
    """返回 {paper_id: [(pq, question), ...]}（按 sort 排）。"""
    rows = s.execute(
        select(PaperQuestion, Question, PaperSection, Paper)
        .join(Question, PaperQuestion.question_id == Question.id)
        .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
        .join(Paper, PaperSection.paper_id == Paper.id)
    ).all()
    by_paper: dict[int, list] = defaultdict(list)
    for pq, q, sec, p in rows:
        by_paper[p.id].append((pq, q, sec, p))
    for lst in by_paper.values():
        lst.sort(key=lambda t: (t[2].sort or 0, t[0].sort or 0))
    return by_paper


def find_dups(s):
    by_paper = collect(s)
    hits = []
    for pid, items in by_paper.items():
        seen: dict[tuple, list] = defaultdict(list)
        for pq, q, sec, p in items:
            key = (norm_stem(q.stem), norm_options(q.options))
            seen[key].append((pq, q, sec, p))
        for key, lst in seen.items():
            if len(lst) < 2:
                continue
            hits.append((pid, lst, key))
    return hits


def describe(lst):
    out = []
    for pq, q, sec, p in lst:
        out.append(
            f"    qid={q.id} pq.sort={pq.sort} q.no={q.number} mod={q.module_id} "
            f"ans={q.answer} src={q.source_note} | {(q.stem or '')[:70]!r}"
        )
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true", help="删除冗余的那份（保留 paper 内 sort 最小的一份）")
    args = ap.parse_args()

    with SessionLocal() as s:
        hits = find_dups(s)
        print(f"发现重复组：{len(hits)}")
        for pid, lst, key in hits:
            p = lst[0][3]
            print("=" * 72)
            print(f"卷 {p.id} {p.name!r}  组数={len(lst)}  题面={key[0][:60]!r}")
            print(describe(lst))
        if not args.fix:
            print("\n（加 --fix 执行删除）")
            return

        # ---------- 删除 ----------
        from sqlalchemy import delete

        from app.models import (
            AnswerRecord,
            FavoriteQuestion,
            WrongItem,
            question_knowledge_point,
        )

        removed = 0
        for pid, lst, key in hits:
            # 保留 paper 内 sort 最小的那份
            keep = min(lst, key=lambda t: (t[0].sort or 0))[1]
            for pq, q, sec, p in lst:
                if q.id == keep.id:
                    continue
                s.execute(
                    delete(PaperQuestion).where(
                        PaperQuestion.section_id == pq.section_id,
                        PaperQuestion.question_id == q.id,
                    )
                )
                s.execute(delete(question_knowledge_point).where(question_knowledge_point.c.question_id == q.id))
                for m in (AnswerRecord, WrongItem, FavoriteQuestion):
                    col = [c.name for c in m.__table__.columns]
                    if "question_id" in col:
                        s.execute(delete(m).where(m.question_id == q.id))
                s.delete(q)
                s.flush()
                removed += 1
        s.commit()
        print(f"\n已删除冗余题目 {removed} 道")


if __name__ == "__main__":
    main()
