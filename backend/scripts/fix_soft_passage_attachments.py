"""修「代码块被空位标记污染」+「转录附件该跟材料走却留在题面里」。

问题（2026-12-25，D-6 收尾）
-----------------------------
1. **mermaid 代码块里被塞进「（不作答）」**（架构师 2019 下半年第 53 题）
   —— 上游题面里有一段 mermaid 类图（方法名是 `getCreditRating()`），
   多空归属的改写脚本把**代码块内部**的 `()` 也当成了空位，
   改写成 `getCreditRating（不作答）` → mermaid 语法直接坏掉，图渲染不出来，
   而且代码块里出现「（不作答）」本身就不该有。

2. **转录附件重复**（架构师 2019 下半年第 19/20 题）
   —— 一道两空的题，原图里那块「页面变换表」是**材料**，上游把它抄在题面里。
   抽成题组后，表还留在**每一条**兄弟题的题面里 → 同一张表在组里出现两次。
   正确做法：表随材料走（题组材料里渲染一次）。

3. **「共用图」的三兄弟各抄一份图注**（2019 下半年第 9/10/11 题）
   —— 第 9、10 题题面里只有一句「共用图结构转录…完整结构化重绘见第 11 题」，
   第 11 题才有真正的 mermaid 图。学生做第 9 题时**看不到图**。

修法
----
* 代码块内的空位标记**还原**成上游原文（从上游题库取原文，不猜）。
* 把「题面里最后一个空之后」的转录附件（引用块 + 表格 + 代码）**搬进题组材料**；
  题面只留本题的提问；组内每条题面统一指向材料。
* 「见第 N 题」这类**指针句**在图搬到材料后就不该留（学生已经看到图了），
  只在它指向的图**确实随组走**时才删。

用法（backend 目录）：
    .venv/bin/python -I scripts/fix_soft_passage_attachments.py           # 审计
    .venv/bin/python -I scripts/fix_soft_passage_attachments.py --apply   # 落库
"""

from __future__ import annotations

import argparse
import json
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
    QuestionGroup,
)

_ROOT = Path(__file__).resolve().parents[2]
_RAW = _ROOT / "data/raw/ruankao/data"

# 代码块（```…```）
_FENCE = re.compile(r"```.*?```", re.S)
# 代码块里被塞进的多空标记（**只认全角** —— 上游 ASCII 的 `()` 是真代码）
_POLLUTED = re.compile(r"[（(]\s*不作答\s*[）)]")
# 转录附件的起始：引用块行（`> `）
_QUOTE = re.compile(r"(?m)^[ \t]*>[ \t]")
# 空位（与 extract_soft_passages 一致：已归位的「（不作答）」也算空位）
_SLOT = re.compile(r"[（(]\s*(?:不作答)?\s*[）)]")
_NOASK = "（不作答）"
_BLANK = "（ ）"

# 「完整结构化重绘见第 11 题」这类**指针句**（图已经随材料走了就不用再说）
_POINTER = re.compile(r"(?:；|。|，)?\s*(?:完整)?(?:结构化重绘|图|表)[^。；\n]{0,12}见第\s*\d+\s*题")


# ---------------------------------------------------------------- 上游题库
def load_banks() -> dict[tuple[str, str], dict]:
    """(科目前缀, entry id) → entry。上游题库是题面/选项/解析的**事实源**。"""
    out: dict[tuple[str, str], dict] = {}
    files = {
        "architect": _RAW / "bank.json",
        "analyst": _RAW / "banks/analyst.json",
        "network": _RAW / "banks/network.json",
        "planner": _RAW / "banks/planner.json",
    }
    for code, path in files.items():
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for x in data.get("choices") or []:
            out[(code, x["id"])] = x
    return out


def upstream_stem(banks, source_note: str) -> str | None:
    """按 source_note（`ruankao:<sub>:<id>`）取上游原始题面。"""
    parts = (source_note or "").split(":", 2)
    if len(parts) < 3:
        return None
    entry = banks.get((parts[1], parts[2]))
    return (entry.get("stem") or "") if entry else None


# ---------------------------------------------------------------- 代码块修复
def restore_code_blocks(stem: str, up: str) -> str | None:
    """把代码块**还原成上游原文**（上游里没有多空标记污染）。

    只在「DB 的代码块被污染、且上游有同样多的代码块」时动手 →
    拿上游的代码块逐个替换回去，不猜内容。
    """
    if not up or "```" not in up:
        return None
    db_blocks = _FENCE.findall(stem or "")
    up_blocks = _FENCE.findall(up)
    if len(db_blocks) != len(up_blocks):
        return None
    out = stem
    changed = False
    for db_b, up_b in zip(db_blocks, up_blocks):
        if db_b == up_b:
            continue
        if not _POLLUTED.search(db_b):
            continue  # 不是被污染的（差异另有原因）→ 不动
        if _POLLUTED.search(up_b):
            continue  # 上游也脏 → 不动
        out = out.replace(db_b, up_b)
        changed = True
    return out if changed else None


# ---------------------------------------------------------------- 转录附件拆分
def split_attachment(stem: str) -> tuple[str, str]:
    """题面 → (正文提问, 转录附件)。

    转录附件 = 题面里**最后一个空之后**、以引用块（`> `）开头的那段
    （原图的表格转录 / 结构化重绘示意）—— 它属于材料，不属于提问。
    """
    marks = list(_SLOT.finditer(stem or ""))
    if not marks:
        return stem, ""
    tail = stem[marks[-1].end():]
    m = _QUOTE.search(tail)
    if not m:
        return stem, ""
    cut = marks[-1].end() + m.start()
    body = stem[:cut].rstrip()
    attach = stem[cut:].strip()
    return body, attach


def strip_pointer(text: str) -> str:
    """删掉「…见第 N 题」这类指针句（图已经随材料走了）。"""
    return _POINTER.sub("", text or "").strip()


def rewrite_stem_with_material(stem: str, index: int) -> str:
    """把题面改写成「只留本题的空 + 提问」（**去掉转录附件**）。

    index = 本题在组内的序号；兄弟空 → 「（不作答）」。
    """
    body, _attach = split_attachment(stem or "")
    marks = list(_SLOT.finditer(body))
    if not marks:
        return stem
    out: list[str] = []
    last = 0
    for i, m in enumerate(marks):
        out.append(body[last:m.start()])
        out.append(_BLANK if i == index else _NOASK)
        last = m.end()
    out.append(body[last:])
    text = "".join(out)
    # 去掉材料段（第一个空之前）
    first = _SLOT.search(text)
    if first:
        text = text[first.start():]
    return text.strip()


def norm(text: str) -> str:
    """归一化题面（去空白 + 把「（不作答）」并成「（ ）」）——用于判同题。"""
    return re.sub(r"\s+", "", (text or "").replace(_NOASK, _BLANK))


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
    """同题（归一化后）且连续的分组。

    归一化时**先剥掉转录附件** —— 否则「有图的那条」与「只有图注的那条」
    会被当成两道不同的题，分不出组（实测：2019 下半年第 9/10/11 题）。
    """
    runs = []
    i = 0
    while i < len(items):
        j = i
        while j + 1 < len(items):
            a, _ = split_attachment(items[j][1].stem or "")
            b, _ = split_attachment(items[j + 1][1].stem or "")
            if norm(a) == norm(b) and a:
                j += 1
            else:
                break
        if j > i:
            runs.append(items[i:j + 1])
        i = j + 1
    return runs


def main(apply: bool = True) -> None:
    banks = load_banks()
    n_code = n_attach = n_group = n_ptr = 0

    with SessionLocal() as sess:
        # ---- 1) 代码块还原 --------------------------------------------
        for q in sess.scalars(select(Question)).all():
            up = upstream_stem(banks, q.source_note or "")
            fixed = restore_code_blocks(q.stem or "", up or "")
            if fixed is None:
                continue
            print(f"[代码块还原] id={q.id} src={q.source_note}")
            print(f"    旧: {(q.stem or '')[:110]}")
            print(f"    新: {fixed[:110]}")
            if apply:
                q.stem = fixed
            n_code += 1
        sess.flush()

        # ---- 2) 转录附件搬进题组材料 ------------------------------------
        by_paper = collect(sess)
        for pid, items in by_paper.items():
            for run in find_runs(items):
                stem = run[0][1].stem or ""
                blanks = len(list(_SLOT.finditer(stem)))
                if blanks != len(run):
                    continue  # 空数与条数不符 → 不是多空拆分
                answers = [q.answer for _pq, q, _s, _p in run]
                if len(set(answers)) != len(run):
                    continue  # 答案有重复 → 是真重复题，不是多空
                # 组里的附件（去掉指针句）
                atts: list[str] = []
                for _pq, q, _s, _p in run:
                    _body, attach = split_attachment(q.stem or "")
                    if not attach:
                        continue
                    cleaned = strip_pointer(attach)
                    if cleaned and cleaned not in atts:
                        atts.append(cleaned)
                if not atts:
                    continue
                body, _ = split_attachment(stem)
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
                        material=(body + "\n\n" + "\n\n".join(atts)).strip(),
                        material_format="text",
                        extra={"gtype": "soft_passage", "soft_module": "shared_passage"},
                    )
                    sess.add(grp)
                    sess.flush()
                    n_group += 1
                else:
                    mat = grp.material or ""
                    for a in atts:
                        if a not in mat:
                            mat = (mat.rstrip() + "\n\n" + a).strip()
                    grp.material = mat
                for idx, (_pq, q, _s, _p) in enumerate(run):
                    new_stem = rewrite_stem_with_material(stem, idx)
                    if new_stem != q.stem:
                        print(f"[附件搬进材料] [{pname}] #{q.number} id={q.id}")
                        print(f"    旧: {(q.stem or '')[:110]}")
                        print(f"    新: {new_stem[:110]}")
                        if apply:
                            q.stem = new_stem
                        n_attach += 1
                    if apply and q.group_id is None:
                        q.group_id = grp.id

        if apply:
            sess.commit()
            print(f"\n代码块还原 {n_code} 道 · 题面去附件 {n_attach} 条 · 新建题组 {n_group} 个")
        else:
            print(f"\n将还原代码块 {n_code} 道 · 题面去附件 {n_attach} 条 · 新建题组 {n_group} 个")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    _args = ap.parse_args()
    main(_args.apply)
