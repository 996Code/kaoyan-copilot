"""按**上游原始数据**（fixtures）给软考「一题多空」题定归属，并把兄弟空标成「（不作答）」。

背景（2026-12-22，遗留 A-2）
--------------------------------
软考五科（高项/分析师/架构师/网规师/规管师）有一批单选题，上游把**一道原题拆成
多条 Question**（每条考一个空），但每条带的都是**完整合并题干**（所有空都在），
且**没有**「本题是第几空」的标记 —— 标记在原始 JSON 里，导入时被洗掉了。

结果：学生看到一道题里有**两个空**，不知道该填哪个。

**归属怎么判（唯一事实源 = `scripts/fixtures/ruankao_*.json`）**
上游 fixtures 里每条 entry 都带 `questionNo`（原卷题号）。据此有两条规则：

  * **规则 M（硬证据）**：entry 的题干里写着「请作答第N空。」—— 上游**明说**
    本题考第 N 空。实测 42 条这种标记，全部可解析。
  * **规则 U（同组按序）**：同一卷、同一题干骨架的一组 entry，按 `questionNo`
    升序排，第 k 条 → 第 k 个空位（空位按出现顺序）。

**规则 U 的可信度（fixtures 上实测）**
  * 组内**存在 M 标记**时，U 与 M 一致 **79/81（97.5%）**；
  * 2 条不一致的组都是「题干用**编号空**（(43)(44)）而组内题号是 65/66」→
    **编号空与原卷题号不是同一套编号**，此时 U 不可信 → **弃用**；
  * 组内**答案值重复**（同一空的两个来源副本）→ 题号顺序无意义 → **弃用**；
  * 组内条目数 ≠ 空位数（只导入了部分兄弟题）→ **弃用**；
  * 组内题号不连续 → **弃用**。

**弃用规则 A**
早先还试过「entry 的 questionNo 出现在题干编号空里」这条规则，但实测它与
M 标记**冲突 10/12**（编号空与原卷题号本来就是两套编号）→ **已弃用**。

**误改比不改更糟** —— 改错会把**另一空的信息从题面里删掉**，那比留两个空更糟。
所以判不出归属的题**一律不动**。

**幂等**：改写后本题是「（ ）」、兄弟空是「（不作答）」，再跑不会二次改写。

用法（backend 目录）：
  .venv/bin/python -I scripts/fix_gaoxiang_multiblank_fixtures.py --dry
  .venv/bin/python -I scripts/fix_gaoxiang_multiblank_fixtures.py
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.gaoxiang_multiblank import (  # noqa: E402
    _is_composite,
    _rewrite,
    parse_blanks,
)
from app.core.question_rebuild import purge_exam_records_for_questions  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

SUBJECT_CODES = ("gaoxiang", "analyst", "architect", "network", "planner")
FIXTURES = ("ruankao_network", "ruankao_architect", "ruankao_analyst", "ruankao_planner", "itpm")

# 上游「请作答第N空。」标记（含中文数字）
_LEAD_BLANK = re.compile(
    r"^\s*请作答第\s*([0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*(?:个)?\s*空"
)
_CN = "一二三四五六七八九十"


def _cn_to_int(s: str) -> int:
    """「三」→「3」「十二」→「12」。"""
    if s.isdigit():
        return int(s)
    if "十" in s:
        head, _, tail = s.partition("十")
        return (int(head) if head else 1) * 10 + (int(tail) if tail else 0)
    i = _CN.find(s)
    return i + 1 if i >= 0 else 0


def _marker_slot(stem: str, nblank: int) -> int:
    """从「请作答第N空」读出空位序号（0 基）；读不出返回 -1。"""
    m = _LEAD_BLANK.match(stem or "")
    if not m:
        return -1
    n = _cn_to_int(m.group(1))
    return n - 1 if 1 <= n <= nblank else -1


def _skeleton(stem: str) -> str:
    """题干骨架：把所有空位抹成 ⟦⟧、数字抹成 #、空白去掉。"""
    t = re.sub(r"[（(]\s*[0-9]{1,3}\s*[)）]", "⟦⟧", stem or "")
    t = re.sub(r"[（(]\s*[)）]", "⟦⟧", t)
    t = re.sub(r"[0-9]+", "#", t)
    return re.sub(r"\s+", "", t)


def _opts(entry: dict) -> dict[str, str]:
    o = entry.get("options")
    if isinstance(o, dict):
        return {k: (v or "") for k, v in o.items()}
    if isinstance(o, list):
        return {
            x.get("key"): (x.get("text") or "")
            for x in o
            if isinstance(x, dict)
        }
    return {}


def _ans_value(entry: dict) -> str:
    """entry 的答案**文本**（用来识别「同一个空的多个来源副本」）。"""
    opts = _opts(entry)
    a = (entry.get("answer") or "").strip().upper()
    return (opts.get(a) or "").strip()


def _fid_of(note: str | None) -> str | None:
    """`source_note` → fixtures 里的 entry id。

    形态：`ruankao:<科目前缀>:<entry id>` 或 `ruankao:<entry id>`。
    """
    m = re.match(r"ruankao:(?:[^:]+:)?(.+)$", note or "")
    return m.group(1) if m else None


class _Stub:
    """`_is_composite` 只需要 options + answer。"""

    def __init__(self, options: dict, answer):
        self.options = options
        self.answer = (answer or "").strip()


def load_fixtures() -> dict[str, dict]:
    """entry id → entry。"""
    out: dict[str, dict] = {}
    base = Path(__file__).resolve().parent / "fixtures"
    for name in FIXTURES:
        p = base / f"{name}.json"
        if not p.exists():
            continue
        for c in json.loads(p.read_text(encoding="utf-8")).get("choices") or []:
            out[c["id"]] = c
    return out


def build_groups(fixtures: dict[str, dict]) -> dict[tuple, list[dict]]:
    """(期次, 题干骨架) → 组内 entry 列表。"""
    groups: dict[tuple, list[dict]] = collections.defaultdict(list)
    for c in fixtures.values():
        s = c.get("stem") or ""
        if not s:
            continue
        groups[(c.get("term"), _skeleton(s))].append(c)
    return groups


def adjudicate(
    fid: str | None,
    nblank: int,
    fixtures: dict[str, dict],
    groups: dict[tuple, list[dict]],
) -> tuple[int | None, str, str]:
    """定归属 → (空位序号 or None, 规则, 依据/弃用原因)。"""
    entry = fixtures.get(fid) if fid else None
    if entry is None:
        return None, "", "无 fixture 源条目"
    _text, cblanks = parse_blanks(entry.get("stem") or "")
    if len(cblanks) != nblank:
        return None, "", "fixture/DB 空位数不一致"

    # 规则 M：上游明说「请作答第N空」
    m = _marker_slot(entry.get("stem") or "", nblank)
    if m >= 0:
        return m, "M", "上游「请作答第N空」标记"

    # 规则 U：同组按原卷题号升序 ↔ 空位顺序
    key = (entry.get("term"), _skeleton(entry.get("stem") or ""))
    group = groups.get(key, [])
    if len(group) != nblank:
        return None, "", f"组内条目 {len(group)} ≠ 空位 {nblank}"
    nos = [c.get("questionNo") for c in group]
    if any(x is None for x in nos):
        return None, "", "组内缺题号"
    if len(set(nos)) != len(nos):
        return None, "", "组内题号重复"
    srt = sorted(nos)
    if not all(srt[i + 1] - srt[i] == 1 for i in range(len(srt) - 1)):
        return None, "", "组内题号不连续"
    vals = [_ans_value(c) for c in group]
    if len(set(vals)) != len(vals):
        return None, "", "组内答案值重复（同一空的多个来源副本）"
    nums = sorted(b.inner for b in cblanks if b.kind == "num")
    if nums and sorted(str(x) for x in srt) != nums:
        return None, "", f"编号空 {nums} 与组内题号 {srt} 对不上"
    order = sorted(range(len(group)), key=lambda i: nos[i])
    for k, i in enumerate(order):
        if group[i]["id"] == fid:
            return k, "U", f"同组题号 {srt} 连续 ↔ 空位顺序"
    return None, "", "组内未找到"


def main(dry: bool) -> None:
    fixtures = load_fixtures()
    groups = build_groups(fixtures)

    changed: list[tuple[Question, str, str]] = []
    rejected: collections.Counter = collections.Counter()
    rejected_ex: dict[str, list] = {}

    with SessionLocal() as session:
        for code in SUBJECT_CODES:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                print(f"[{code}] 科目不存在，跳过")
                continue
            mod_ids = [
                m.id
                for m in session.scalars(
                    select(Module).where(Module.subject_id == subject.id)
                ).all()
            ]
            rows = session.scalars(
                select(Question).where(
                    Question.module_id.in_(mod_ids),
                    Question.qtype == "single_choice",
                )
            ).all()

            n_changed = 0
            for q in rows:
                text, blanks = parse_blanks(q.stem or "")
                if len(blanks) < 2:
                    continue
                opts = {o.get("key"): (o.get("text") or "") for o in (q.options or [])}
                ans = (q.answer or "").strip()
                empties = [i for i, b in enumerate(blanks) if b.kind == "empty"]
                noasks = [i for i, b in enumerate(blanks) if b.kind == "noask"]
                if len(empties) == 1 and len(noasks) == len(blanks) - 1:
                    continue  # 已归一（幂等）
                # 选项本身是**组合值** → 一道题同时填多个空，不压扁
                if _is_composite(_Stub(opts, ans)):
                    continue
                slot, rule, why = adjudicate(
                    _fid_of(q.source_note), len(blanks), fixtures, groups
                )
                if slot is None:
                    rejected[why] += 1
                    rejected_ex.setdefault(why, []).append((code, q.id))
                    continue
                # 题干里已有「（不作答）」却把该空判成答案 → 冲突，不动
                if slot in noasks:
                    rejected["与既有「（不作答）」标记冲突"] += 1
                    rejected_ex.setdefault(
                        "与既有「（不作答）」标记冲突", []
                    ).append((code, q.id))
                    continue
                new_stem = _rewrite(text, blanks, slot)
                if not new_stem or new_stem == q.stem:
                    continue
                changed.append((q, new_stem, rule))
                n_changed += 1

            print(f"[{code}] {subject.name}：改写 {n_changed} 道")

        print(f"\n合计改写 {len(changed)} 道（规则分布：{collections.Counter(c[2] for c in changed)}）")
        for q, new_stem, rule in changed[:40]:
            print(f"  id={q.id} no={q.number} rule={rule}")
            print(f"    旧: {(q.stem or '')[:120]}")
            print(f"    新: {new_stem[:120]}")
        if len(changed) > 40:
            print(f"  …（其余 {len(changed) - 40} 道略）")

        print("\n判不出归属（保持原样）：")
        for why, n in rejected.most_common():
            print(f"  {n:3d}  {why}")

        if dry:
            session.rollback()
            print("\n（dry-run，未写库）")
            return

        for q, new_stem, _rule in changed:
            q.stem = new_stem
        session.commit()
        print(f"\n已写库 {len(changed)} 道")

        ids = [q.id for q, _s, _r in changed]
        if ids:
            n = purge_exam_records_for_questions(session, ids)
            session.commit()
            print(f"清理模考记录 {n} 条")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
