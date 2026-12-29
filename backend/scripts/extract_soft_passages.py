"""把「长材料 + 多个空」的多空题抽成题组：材料只渲染一次。

问题（2026-12-24 审计发现）
--------------------------
软考的多空题（英语长阅读、案例背景题）把**整段材料抄在每一条 Question 的题面里**：

    题面：'A requirement is simply a statement of what the system must do ...
           Requirements evolve from broad statements of overall（ ）from the system to
           detailed statements of the business capabilities ... The（ ）represents a major
           feasibility analysis activity ... （ ）is a measure of how well the solution
           will work in the organization. ...'

上游把这一道题拆成 5 条 Question（每条一个选项组 + 一个答案），**每条的题面都是
那整段材料**。学生做题时每翻一题都要重读一遍同一大段英文 —— 慢且占屏。

修法：把「第一个空之前」的材料段抽成 **QuestionGroup.material**（gtype=soft_passage），
每条 Question 的题面只留「（本题要答的空）…（末尾的提问）」。

判据（保守）：
  * 同一份卷里**紧挨着**的 N 条，题面（把「（不作答）」归位后）完全相同；
  * 题面里至少 2 个空；
  * N == 空数（每条答一个空）；
  * 材料的正文长度 ≥ 60 字（太短不值得抽组）。

用法（backend 目录）：
    .venv/bin/python -I scripts/extract_soft_passages.py            # 审计
    .venv/bin/python -I scripts/extract_soft_passages.py --apply    # 落库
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
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    QuestionGroup,
)

_EMPTY = re.compile(r"[（(]\s*[）)]")
# 空位占位符：**已归位的**「（不作答）」也是空位（「（ ）」是本题要答的那个）
_SLOT = re.compile(r"[（(]\s*(?:不作答)?\s*[）)]")
_NOASK = "（不作答）"
_WS = re.compile(r"\s+")

# **转录附件**：题面里以引用块（`> `）开头的那段「原图转录」说明 + 表格/代码。
# 它属于**材料**，不属于某一道题的提问 → 抽组时必须搬进题组材料，
# 否则同一张表会在兄弟题里各抄一份（实测：2019 下半年「材料 19」两题各带一份表）。
_ATTACH_HEAD = re.compile(r"(?m)^[ \t]*>[ \t]")

_MIN_MATERIAL = 60


def norm(t: str) -> str:
    """题面归一化（判「是不是同一道题」用）。

    两处归一化，缺一不可：
      ① 去空白 + 把「（不作答）」并回「（ ）」—— 兄弟题只差在哪个空是本题的；
      ② **去掉「请作答第N个空。」前缀** —— 上游把归属标记写在题面开头，
         兄弟题的前缀不同（「第1个空」vs「第2个空」），不剥掉就归不到一组
         （实测：分析师 2019 上半年第 10/11 题因此各自带一份材料，
         抽不成题组，学生每题都要重读一遍材料）。
    """
    from app.core.page_noise import strip_question_label

    t = strip_question_label(t or "")
    return _WS.sub("", t.replace(_NOASK, "（ ）"))


def collect(sess):
    rows = sess.execute(
        select(PaperQuestion, Question, PaperSection, Paper)
        .join(Question, PaperQuestion.question_id == Question.id)
        .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
        .join(Paper, PaperSection.paper_id == Paper.id)
    ).all()
    by_paper: dict[int, list] = defaultdict(list)
    for pq, q, sec, p in rows:
        by_paper[p.id].append((pq, q, sec, p))
    for lst in by_paper.values():
        lst.sort(key=lambda t: t[0].sort or 0)
    return by_paper


def find_runs(items):
    """同题面（归位后）且连续的分组。"""
    runs = []
    i = 0
    while i < len(items):
        j = i
        while j + 1 < len(items):
            a = items[j][1]
            b = items[j + 1][1]
            if norm(a.stem) == norm(b.stem) and a.stem:
                j += 1
            else:
                break
        if j > i:
            runs.append(items[i : j + 1])
        i = j + 1
    return runs


def split_material(stem: str) -> tuple[str, str] | None:
    """题干 → (材料段, 提问段)。材料段 = 第一个空之前；提问段 = 最后一个空之后。"""
    marks = list(_SLOT.finditer(stem or ""))
    if len(marks) < 2:
        return None
    material = (stem[: marks[0].start()] or "").strip()
    tail = (stem[marks[-1].end() :] or "").strip()
    if len(norm(material)) < _MIN_MATERIAL:
        return None
    return material, tail


def rewrite_stem(stem: str, index: int) -> str:
    """本题要答的空 → 「（ ）」，其余 → 「（不作答）」；去掉材料段。"""
    marks = list(_SLOT.finditer(stem or ""))
    if not marks:
        return stem
    out: list[str] = []
    last = 0
    for idx, m in enumerate(marks):
        out.append(stem[last : m.start()])
        out.append("（ ）" if idx == index else _NOASK)
        last = m.end()
    out.append(stem[last:])
    body = "".join(out)
    # 去掉材料段（第一个空之前）
    first = _SLOT.search(body)
    if first:
        body = body[first.start() :]
    return body.strip()


def main(apply: bool = True) -> None:
    groups_made = 0
    questions_rewritten = 0
    with SessionLocal() as sess:
        by_paper = collect(sess)
        for pid, items in by_paper.items():
            for run in find_runs(items):
                stem = run[0][1].stem or ""
                split = split_material(stem)
                if not split:
                    continue
                material, _tail = split
                n = len(run)
                blanks = len(list(_SLOT.finditer(stem)))
                if blanks != n:
                    continue
                # 每条的空必须各不相同（否则是重复题不是多空）
                answers = [q.answer for _pq, q, _s, _p in run]
                if len(set(answers)) != n:
                    continue
                pname = run[0][3].name
                mod_id = run[0][1].module_id
                title = f"{pname} · 材料 {run[0][1].number}"
                grp = sess.scalar(
                    select(QuestionGroup).where(
                        QuestionGroup.module_id == mod_id,
                        QuestionGroup.title == title,
                    )
                )
                if grp is None:
                    grp = QuestionGroup(
                        module_id=mod_id,
                        year=run[0][1].year,
                        title=title,
                        material=material,
                        material_format="text",
                        extra={"gtype": "soft_passage", "soft_module": "shared_passage"},
                    )
                    sess.add(grp)
                    sess.flush()
                    groups_made += 1
                for idx, (pq, q, _s, _p) in enumerate(run):
                    new_stem = rewrite_stem(stem, idx)
                    if new_stem != q.stem:
                        q.stem = new_stem
                        questions_rewritten += 1
                    q.group_id = grp.id
                print(f"[{pname}] 第 {run[0][1].number} 题：{n} 个空 → 抽成题组「{title}」")
        if apply:
            sess.commit()
            print(f"\n新建题组 {groups_made} 个 · 改写题面 {questions_rewritten} 条")
        else:
            print(
                f"\n将新建题组 {groups_made} 个 · 改写题面 {questions_rewritten} 条"
                "（加 --apply 落库）"
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
