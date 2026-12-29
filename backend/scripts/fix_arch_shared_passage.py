"""补回**共享材料段落**：架构师 2024 上半年两组英文阅读题的题干材料。

背景（2026-12-24，遗留 A 收尾）
--------------------------------
架构师 2024 上半年有两组「阅读以下英文段落，回答第 N-N 题」的题：

    ### 第68题
    **题目**: 阅读以下关于软件工程的英文段落，回答第68-72题。

    Software engineering is the application of a systematic, disciplined,
    quantifiable approach to the development, operation, and maintenance of
    software. The（68）is the area of a problem that needs to be solved. …
    ---

    ### 第69题
    **题目**: （69）处应填入（  ）。
    …

导入时**共享材料被丢掉了** —— 只剩「（ ）处应填入（ ）」这么一句，学生根本
不知道该填什么（而且「（69）」是**原卷题号**不是空位）。

**怎么补**
  * 材料原文在**上游原始数据**里（`data/raw/awesome-ruankao/真题/系统架构设计师/
    2024年上半年/综合知识.md` 的 `### 第68题` / `### 第73题` 正文）；
  * 每道子题的**空位**用**原卷题号**定位（「（68）」…「（72）」）→ 在材料里
    把本题的题号替换成「（ ）」，兄弟题号保持原样（它们是别的子题的空）；
  * 建一个 `QuestionGroup` 装材料，子题挂上去（`group_id`）→ 前端会把
    「共享材料」渲染在题干上方；
  * 题干改成「阅读上面的材料，第 69 题的空应填入（ ）。」—— 只留**一个**空
    （真正的作答位），「第 69 题」用**原卷题号**说明对应材料的哪一处。

**为什么每道子题一个题组**
题组的 material 是「这段材料里**本题那个空**被挖掉」的版本 → 同一段材料要按
子题存 N 份（否则兄弟题会看到别人的空）。前端按 `group_id` 渲染，天然隔离。

**幂等**：题已经挂了题组（group_id 非空）→ 跳过。

用法（backend 目录）：
    .venv/bin/python -I scripts/fix_arch_shared_passage.py --dry
    .venv/bin/python -I scripts/fix_arch_shared_passage.py
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Module, Question, QuestionGroup, Subject  # noqa: E402

# 上游原始数据（相对仓库根）
RAW = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "raw"
    / "awesome-ruankao"
    / "真题"
    / "系统架构设计师"
    / "2024年上半年"
    / "综合知识.md"
)

# 组定义：(共享材料的「引导题」题号, 子题题号列表)
GROUPS = {
    "software-engineering": (68, [68, 69, 70, 71, 72]),
    "software-architecture": (73, [73, 74, 75]),
}

_SEC = re.compile(r"^###\s*第\s*(\d+)\s*题\s*$", re.M)


def _sections(md: str) -> dict[int, str]:
    """上游 markdown → {题号: 该节正文}。"""
    out: dict[int, str] = {}
    marks = list(_SEC.finditer(md))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(md)
        body = md[m.end(): end]
        # 去掉尾部的 `---` 分隔线
        body = re.split(r"\n---\s*\n", body)[0]
        out[int(m.group(1))] = body.strip()
    return out


def _material_of(body: str) -> str:
    """从一节正文里取出「共享材料正文」。

    形态：`**题目**: 阅读以下…回答第68-72题。` 之后是材料段落，
    直到 `**答案**` / `**解析**` 之前。
    """
    body = re.sub(r"^\s*\*\*题目\*\*:\s*阅读以下[^\n]*\n+", "", body)
    body = re.sub(r"^\s*\*\*题目\*\*:\s*[^\n]*\n+", "", body)
    m = re.search(r"\n\s*\*\*(?:答案|解析)\*\*", body)
    if m:
        body = body[: m.start()]
    return body.strip()


def _fill(material: str, target_no: int, siblings: list[int]) -> str:
    """把本题的空位标成「（ ）」，兄弟题的空保持原样。"""
    out = material
    for no in siblings:
        if no == target_no:
            continue
        out = out.replace(f"（{no}）", f"（{no}\x00）")
    out = out.replace(f"（{target_no}）", "（ ）")
    out = out.replace("\x00", "")
    return out


def _stem_of(no: int) -> str:
    """子题题干：只留**一个**作答空，「第 N 题」用原卷题号定位。"""
    return f"阅读上面的材料，第 {no} 题的空应填入（ ）。"


def main(dry: bool) -> None:
    if not RAW.exists():
        print(f"上游原始数据不存在：{RAW}")
        print("（无法补回共享材料 —— 需要 data/raw 下的 awesome-ruankao 仓库）")
        return
    md = RAW.read_text(encoding="utf-8")
    secs = _sections(md)
    print(f"上游原始数据：{RAW}")
    print(f"解析出 {len(secs)} 节")

    changed = 0
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == "architect"))
        if subject is None:
            print("架构师科目不存在，跳过")
            return
        mods = session.scalars(
            select(Module).where(Module.subject_id == subject.id)
        ).all()
        mod_ids = [m.id for m in mods]
        qs = session.scalars(
            select(Question).where(
                Question.module_id.in_(mod_ids), Question.qtype == "single_choice"
            )
        ).all()
        # **按 source_note 定位**，不用 `number` —— 架构师 2024 上/下半年都从 1
        # 开始编号，`number` 会撞车（实测 no=68 有 2024上/2024下两道）。
        by_no = {}
        for q in qs:
            m = re.search(r"real-2024年上半年-(\d{3})$", q.source_note or "")
            if m:
                by_no[int(m.group(1))] = q

        for name, (lead_no, nos) in GROUPS.items():
            body = secs.get(lead_no)
            if not body:
                print(f"[{name}] 上游没有第{lead_no}题节，跳过")
                continue
            material = _material_of(body)
            if not material:
                print(f"[{name}] 第{lead_no}题节里没有材料正文，跳过")
                continue
            subs = [(no, by_no.get(no)) for no in nos]
            subs = [(no, q) for no, q in subs if q is not None]
            if not subs:
                print(f"[{name}] 找不到子题，跳过")
                continue
            # **引导题本身不是子题** —— 上游 md 里第68/73题是「阅读以下…回答第N-N题」
            # 的**引导节**（没有选项），它的题号与子题号重叠但**不是同一道题**。
            # DB 里 68 = 「乳制品加工厂」（来自另一份上游，题号错位）→ 不能当子题处理。
            #
            # 「处应填入」是**改写前**的形态 —— 补过一次后题干会变成
            # 「阅读上面的材料，第 N 题的空应填入（ ）」→ 用 group_id 判幂等。
            subs = [
                (no, q)
                for no, q in subs
                if "处应填入" in (q.stem or "") or q.group_id
            ]
            if not subs:
                print(f"[{name}] 找不到「处应填入」型子题，跳过")
                continue
            # 已经挂了题组 → 跳过（幂等）
            if all(q.group_id for _no, q in subs):
                print(f"[{name}] 已补过，跳过")
                continue
            title = f"阅读以下段落，回答第 {nos[0]}-{nos[-1]} 题"
            # **每道子题一个题组** —— 题组的 material 是「这段材料里本题那个空被挖掉」
            # 的版本，所以同一段材料要按子题存 N 份（否则兄弟题会看到别人的空）。
            for no, q in subs:
                mat = _fill(material, no, nos)
                if not dry:
                    group = QuestionGroup(
                        module_id=q.module_id,
                        year=2024,
                        title=title,
                        material=mat,
                        material_format="text",
                    )
                    session.add(group)
                    session.flush()
                    q.stem = _stem_of(no)
                    q.group_id = group.id
                print(f"  第{no}题 id={q.id} → 挂到题组（材料 {len(mat)} 字）")
            changed += len(subs)

        if dry:
            session.rollback()
            print(f"\n（dry-run，将补 {changed} 道；未写库）")
        else:
            session.commit()
            print(f"\n已补 {changed} 道（含共享材料）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
