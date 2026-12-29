"""公考行测多选题的**少选计分口径**落库：按源卷卷面说明判定，写进 `raw.partial_credit`。

背景（2026-12-29 审计）
----------------------
`app/core/grading_objective.py` 是全站唯一客观题判分入口，少选给多少分由
题目 `raw.partial_credit` 决定：

    "none"         → 少选不得分
    "proportional" → 少选按比例得分（选中的正确项数 ÷ 正确项总数）
    "half"         → 少选给一半分（历史默认）

**此前所有公考多选题都没写过这个字段** → 一律落到 "half"。但源卷写得很清楚：

  * 上海卷（2008-2023 多数年份）：「多选、少选或错选，均不得分」；
  * 北京卷：「错选、多选、少选均不得分，但也不倒扣分」；
  * 湖南卷：「错选、多选、少选均不得分」；
  * 天津选调卷（2016/2017/2018）：「错选、多选、未选均不得分，**少选按比例得分**」。

口径不落到题目上 = 学生按官方规则作答却被判错（少选本该 0 分却给了 ½ 分，
或反之），成绩对不上真题答案 —— 这是**判分事实错误**，不是风格问题。

判定方法
--------
源卷 `data/raw/gwy/gwy-zhenti/**/行测*.md` 的「题型与作答说明」段落里，
每个官方模块名后跟着一句题型说明（如「本部分均为不定项选择题…多选、少选或错选，均不得分」）。
用「概览表模块 → 题号区间」把每道题定位到它所属的官方模块，再读那个模块的说明句：

  * 说明句含「少选按比例得分」 → proportional
  * 说明句含「少选…不得分 / 不给分」 → none
  * 说明句是「均为不定项选择题」但没写计分细则 → 按**同地区同年其他卷**的
    同一模块口径补齐（上海 2013/2014 的「常识应用能力」只写「不定项」，
    但上海 2011/2012/2016 同一模块明文写了「不得分」→ 不得分）
  * 实在找不到 → 不写这个字段（保持历史口径），并在报告里列出

用法（backend 目录）：
    .venv/bin/python -I scripts/fix_gongkao_multi_choice_grading.py            # 审计
    .venv/bin/python -I scripts/fix_gongkao_multi_choice_grading.py --apply    # 落库

**幂等**：跑第二遍 0 改动（只写 raw.partial_credit，不动题面/选项/答案/分值）。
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
    Module, Paper, PaperQuestion, PaperSection, Question, Subject,
)

ROOT = Path(__file__).resolve().parents[2]
PZ_DIR = ROOT / "data" / "raw" / "gwy" / "gwy-zhenti"
TRACK = "gongkao"

# 「- **模块名**（N题） 说明」形式的题型说明行
_INSTR_RE = re.compile(r"^\-\s+\*\*(.+?)\*\*（\d+题）\s*(.*)$", re.M)
# 概览表行：| 模块名 | 题量 | 区间 |
_RANGE_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*\d+\s*\|\s*(\d+)\s*[–\-—]\s*(\d+)\s*\|", re.M)
_Q_HEAD_RE = re.compile(r"### 第 (\d+) 题(.*?)(?=### 第 \d+ 题|\Z)", re.S)
_STEM_CUT_RE = re.compile(r"\n\s*A[.、．]")


def norm_stem(text: str) -> str:
    """题干归一化（与源卷比对用）。

    源卷里的填空下划线是 `\\_`（markdown 转义），库里是 `＿＿＿＿`（全角），
    入库时两者都会被清掉 → 比对前统一抹掉下划线，否则同一道题对不上。
    """
    t = re.sub(r"<sub>.*?</sub>", "", text or "", flags=re.S)
    t = re.sub(r"!\[\]\([^)]*\)", "", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("\\_", "").replace("\\", "")
    t = re.sub(r"[_＿﹍﹎—–\-]{2,}", "", t)
    return re.sub(r"\s+", "", t)


def penalty_of(rule: str) -> str | None:
    """模块说明句 → 少选口径（none / proportional / None=没写）。"""
    if not rule:
        return None
    if "少选按比例" in rule:
        return "proportional"
    if "少选" in rule and ("不得分" in rule or "不给分" in rule):
        return "none"
    return None


def load_source_papers() -> dict[tuple[str, int], dict[str, dict]]:
    """(地区, 年份) → {归一题干: {penalty, module, source_file}}。

    同地区同年多份卷（统考 / A类 / B类 / 行政执法）合并；同一题若在多份卷里
    口径冲突 → 记 conflict（宁可留空交给人工，也不猜）。
    """
    out: dict[tuple[str, int], dict[str, dict]] = defaultdict(dict)
    if not PZ_DIR.exists():
        return out
    for path in sorted(PZ_DIR.rglob("行测*.md")):
        parts = path.parts
        if len(parts) < 3 or not parts[-2].isdigit():
            continue
        region = parts[-3]
        year = int(parts[-2])
        text = path.read_text(encoding="utf-8", errors="ignore")
        head = text.split("## 题目")[0]
        ranges = []
        for m in _RANGE_RE.finditer(head):
            name = m.group(1).strip()
            if name in ("题型模块", "合计"):
                continue
            ranges.append((int(m.group(2)), int(m.group(3)), name))
        instr = {}
        for m in _INSTR_RE.finditer(head):
            instr[m.group(1).strip()] = m.group(2).strip()
        for m in _Q_HEAD_RE.finditer(text):
            num = int(m.group(1))
            body = m.group(2)
            stem_part = _STEM_CUT_RE.split(body)[0]
            key = norm_stem(stem_part)
            if not key:
                continue
            mod = next((n for lo, hi, n in ranges if lo <= num <= hi), "")
            pen = penalty_of(instr.get(mod, ""))
            rec = {"penalty": pen, "module": mod, "file": path.name}
            prev = out[(region, year)].get(key)
            if prev is None:
                out[(region, year)][key] = rec
            elif prev.get("penalty") != rec.get("penalty"):
                # 口径冲突 → 置空（报告里列出来，人工核）
                prev["penalty"] = None
                prev["conflict"] = True
    return out


def build_module_defaults(src: dict[tuple[str, int], dict[str, dict]]) -> tuple[
    dict[tuple[str, str], str], dict[str, str]
]:
    """(地区, 官方模块名) → 口径；以及 地区 → 口径（兜底）。

    同一地区不同年份的同名模块口径应当一致（同一城市的考试规则不会年年变）；
    取**出现过的口径**作为默认（只有一种口径时）；有冲突则不设默认。

    地区级兜底：某些卷（如上海 2017「AB合卷」、上海 2026）**没有概览表也没有
    题型说明**，题定位不到官方模块 —— 此时用该地区其他年份的口径兜底
    （前提是全地区口径唯一，否则不猜）。
    """
    votes: dict[tuple[str, str], set] = defaultdict(set)
    region_votes: dict[str, set] = defaultdict(set)
    for (region, _year), items in src.items():
        for rec in items.values():
            pen = rec.get("penalty")
            mod = rec.get("module") or ""
            if pen:
                region_votes[region].add(pen)
                if mod:
                    votes[(region, mod)].add(pen)
    defaults: dict[tuple[str, str], str] = {}
    for key, pens in votes.items():
        if len(pens) == 1:
            defaults[key] = next(iter(pens))
    region_defaults: dict[str, str] = {}
    for region, pens in region_votes.items():
        if len(pens) == 1:
            region_defaults[region] = next(iter(pens))
    return defaults, region_defaults


REGIONS = (
    "上海", "北京", "天津", "湖南", "江苏", "浙江", "广东", "山东", "河南", "湖北",
    "四川", "重庆", "辽宁", "吉林", "黑龙江", "安徽", "福建", "江西", "山西", "陕西",
    "甘肃", "青海", "海南", "云南", "贵州", "广西", "内蒙古", "新疆", "西藏", "宁夏",
    "河北", "深圳", "广州",
)


def region_of(paper_name: str) -> str | None:
    for r in REGIONS:
        if r in paper_name:
            return r
    return None


def main(apply: bool) -> None:
    src = load_source_papers()
    defaults, region_defaults = build_module_defaults(src)
    print(f"源卷：{len(src)} 个（地区, 年份）组合；模块默认口径 {len(defaults)} 条；"
          f"地区级兜底 {len(region_defaults)} 条")

    with SessionLocal() as session:
        rows = session.execute(
            select(
                Paper.id, Paper.name, Paper.year, Question.id, Question.stem,
                Question.raw, Question.source_note,
            )
            .join(PaperSection, PaperSection.paper_id == Paper.id)
            .join(PaperQuestion, PaperQuestion.section_id == PaperSection.id)
            .join(Question, PaperQuestion.question_id == Question.id)
            .join(Subject, Paper.subject_id == Subject.id)
            .where(Subject.track == TRACK, Question.qtype == "multi_choice")
        ).all()

        # 题 → 该题出现过的（地区, 年份, 模块线索）
        per_q: dict[int, list[tuple[str, int, str]]] = defaultdict(list)
        papers: dict[int, str] = {}
        for pid, pname, year, qid, stem, raw, sn in rows:
            reg = region_of(pname or "")
            if reg:
                per_q[qid].append((reg, year, ""))
            papers[qid] = pname or ""

        # 题干 → 源卷口径（按地区+年份逐卷找）
        decisions: dict[int, tuple[str, str]] = {}   # qid → (penalty, 说明)
        unresolved: list[tuple[int, str]] = []
        for qid, _stem in ((r[3], r[4]) for r in rows):
            if qid in decisions or qid in {u[0] for u in unresolved}:
                continue
            found = None
            for reg, year, _ in per_q.get(qid, []):
                items = src.get((reg, year)) or {}
                rec = items.get(norm_stem(_stem))
                if rec is None:
                    continue
                pen = rec.get("penalty")
                if pen is None and rec.get("module"):
                    pen = defaults.get((reg, rec["module"]))
                if pen:
                    found = (pen, f"{reg}{year}·{rec.get('module') or '?'}·{rec.get('file')}")
                    break
                if pen is None:
                    # 该卷没有概览表/说明（上海 2017 AB 合卷、2026 等）→ 用同地区其他年份兜底
                    fallback = region_defaults.get(reg)
                    if fallback:
                        found = (fallback, f"{reg}{year}·同地区其他年份口径兜底")
                        break
            if found:
                decisions[qid] = found
            else:
                unresolved.append((qid, papers.get(qid, "")))

        print(f"多选题总数 {len({r[3] for r in rows})}；"
              f"能从源卷判定口径 {len(decisions)}；未判定 {len(unresolved)}")

        by_pen = defaultdict(list)
        for qid, (pen, note) in decisions.items():
            by_pen[pen].append((qid, note))
        for pen in ("none", "proportional"):
            print(f"  {pen:14s} {len(by_pen[pen])} 道")

        changed = 0
        for qid, (pen, note) in decisions.items():
            q = session.get(Question, qid)
            if q is None:
                continue
            raw = dict(q.raw or {})
            if raw.get("partial_credit") == pen:
                continue
            raw["partial_credit"] = pen
            raw["partial_credit_source"] = note
            q.raw = raw
            changed += 1
        if apply and changed:
            session.commit()
        print(f"{'已落库' if apply else '待落库'} {changed} 道题的 raw.partial_credit")

        if unresolved:
            print(f"\n未判定口径的 {len(unresolved)} 道题（保持历史口径，需人工核）：")
            by_paper = defaultdict(int)
            for qid, pname in unresolved:
                by_paper[pname] += 1
            for pname, n in sorted(by_paper.items(), key=lambda x: -x[1])[:20]:
                print(f"  {n:3d}  {pname}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    main(args.apply)
