"""软考「一题多空」的归属校正：同一道题拆成 N 条 Question 时，各条该答哪个空。

问题（2026-12-24 审计发现）
--------------------------
一道题里有多个空时，上游会把它拆成 N 条记录（每条一个选项组 + 一个答案）。
但题面里那 N 个空是**没有编号的**（都长成「（ ）」），学生看到的是
「有三个空，选哪个？」——**答哪一空全靠猜**。

上游解析器把这种题的空位编号也一起丢了（只剩「（ ）」），
于是 `resolve_blank_claim()` 判不出归属，导入器原样入库 → 满屏「（ ）」。

修法：**按卷内位置归属**。同一份卷里，题面与选项都相同、且**紧挨着**的
N 条记录就是同一道题的 N 个空 → 第 k 条答第 k 个空。
判据（全部满足才归属，避免张冠李戴）：
  * 同一份卷 + 连续（sort 相邻，中间没有别的题）；
  * 题面（去空白后）完全相同；
  * 选项完全相同；
  * 题面里的空数 == 这组记录数；
  * 空位**没有编号**（编号空位走 `resolve_blank_claim` 的规则 A：编号 == 题号）；
  * 每条的答案互不相同（若相同 → 是真重复题，不是多空）。

用法（backend 目录）：
    .venv/bin/python -I scripts/fix_soft_multiblank.py            # 审计
    .venv/bin/python -I scripts/fix_soft_multiblank.py --apply    # 落库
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
from app.models import (  # noqa: E402
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
)

# 空位：全角/半角括号 + 可选编号 + 空白
_EMPTY = re.compile(r"[（(]\s*(\d{1,3})?\s*[）)]")
# 有编号的空位（编号非空）
_NUMBERED = re.compile(r"[（(]\s*\d{1,3}\s*[）)]")
_WS = re.compile(r"\s+")

_NOASK = "（不作答）"
_BLANK = "（ ）"


def norm(text: str) -> str:
    return _WS.sub("", text or "")


def blank_positions(stem: str) -> list[tuple[int, int, str | None]]:
    """题面里的空位 → [(start, end, 编号或 None)]。"""
    return [(m.start(), m.end(), m.group(1)) for m in _EMPTY.finditer(stem or "")]


def rewrite_by_position(stem: str, index: int) -> str:
    """第 index 个空 → 「（ ）」，其余 → 「（不作答）」。"""
    out: list[str] = []
    last = 0
    idx = 0
    for m in _EMPTY.finditer(stem or ""):
        out.append(stem[last : m.start()])
        out.append(_BLANK if idx == index else _NOASK)
        last = m.end()
        idx += 1
    out.append(stem[last:])
    return "".join(out)


def collect(sess):
    """按卷收集 (paper_question, question)，按 sort 排序。"""
    rows = sess.execute(
        select(PaperQuestion, Question, PaperSection, Paper)
        .join(Question, PaperQuestion.question_id == Question.id)
        .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
        .join(Paper, PaperSection.paper_id == Paper.id)
    ).all()
    by_paper: dict[int, list] = defaultdict(list)
    for pq, q, sec, p in rows:
        by_paper[p.id].append((pq, q, p))
    for lst in by_paper.values():
        lst.sort(key=lambda t: t[0].sort or 0)
    return by_paper


def find_runs(items):
    """找出「同题面 + 同选项 + 连续」的分组。"""
    runs = []
    i = 0
    while i < len(items):
        j = i
        while j + 1 < len(items):
            a = items[j][1]
            b = items[j + 1][1]
            if norm(a.stem) == norm(b.stem) and a.options == b.options:
                j += 1
            else:
                break
        if j > i:
            runs.append(items[i : j + 1])
        i = j + 1
    return runs


def main(apply: bool = True) -> None:
    total_fixed = 0
    total_runs = 0
    with SessionLocal() as sess:
        by_paper = collect(sess)
        for pid, items in by_paper.items():
            for run in find_runs(items):
                total_runs += 1
                stem = run[0][1].stem or ""
                blanks = blank_positions(stem)
                n = len(run)
                numbered = bool(_NUMBERED.search(stem))
                answers = [q.answer for _, q, _ in run]
                if numbered:
                    continue  # 编号空位由 resolve_blank_claim 规则 A 处理
                if len(blanks) != n:
                    continue  # 空数与条数不符 → 不是多空拆分
                if len(set(answers)) != n:
                    continue  # 答案有重复 → 是真重复题，不是多空
                pname = run[0][2].name
                print(f"[{pname}] 第 {run[0][1].number} 题：{n} 个空 → 按位置归属")
                for idx, (_pq, q, _p) in enumerate(run):
                    new_stem = rewrite_by_position(stem, idx)
                    if new_stem != q.stem:
                        if apply:
                            q.stem = new_stem
                        total_fixed += 1
        if apply:
            sess.commit()
            print(f"\n已改写 {total_fixed} 条题面")
        else:
            print(f"\n可归属 {total_runs} 组 · 将改写 {total_fixed} 条题面（加 --apply 落库）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
