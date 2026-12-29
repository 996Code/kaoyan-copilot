"""高项「综合知识」真题卷的**题号校正**：把卷内题的 `number` 改成**原卷题号**。

背景（2026-12-28 审计）
----------------------
高项客观卷是多源合并（ruankao 题库 / 信管网 docx / 老师扫描件 OCR / awesome md /
extra fixture）产出的。合并时用的是「簇内题号众数 + 撞号顺延」——
**题号是重建时重新分配出来的，不是原卷题号**。后果：

  * 学生看到的「第 27 题」在原卷里其实是第 26 题（对答案时对不上）；
  * 一些卷整卷偏移（实测 2024 上半年第 1 批次：从第 26 题起整体 +1，
    2025 上半年第 2 批次：45/75 题号与原卷不符）；
  * 更糟的是**撞号顺延把后面的题全推走了**，2025 上半年第 2 批次有 22 道
    真题在聚类后被截断挤出卷面（该卷 itpm 有 75 题，卷里只放得下 75 个簇，
    溢出的 22 个簇里有 16 个是 itpm 支撑的真题）。

**权威锚点**
----------
原卷题号有两个可靠来源：

  * `data/raw/cnitpm/*.docx`（信管网官方整理）—— 题号 = 原卷题号；
  * `data/raw/awesome-ruankao/真题/信息系统项目管理师/**/*.md`
    （信管网考后回忆整理）—— 头部声明批次，题号 = 原卷题号。

两者互不冲突（实测同题同号 0 冲突）。本脚本把它们汇成「期次 → 题干指纹 →
原卷题号」的锚点表，用**题干指纹**（区分空位角色「（ ）」↔「（不作答）」）
把卷内的题对上号。

处置口径
--------
1. 指纹**精确命中** → 题号改成锚点里的原卷题号；
2. 精确没命中但**相似度 ≥ 0.92** → 也改（上游 OCR 把题面读错几个字是常事）；
3. 都不行 → **保持原样**，并在报告里列出（不猜、不硬套）；
4. 改号后若出现**同号冲突**（两题抢同一个原卷号）→ 保留先出现的那道，
   后面的往后挪（避免答题卡两格对同一题）。

用法（backend 目录）：
    .venv/bin/python -I scripts/fix_gaoxiang_paper_numbers.py            # 审计
    .venv/bin/python -I scripts/fix_gaoxiang_paper_numbers.py --apply    # 落库

**幂等**：跑第二遍 0 改动。
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Paper, PaperQuestion, PaperSection, Question, Subject  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CNITPM_DIR = ROOT / "data" / "raw" / "cnitpm"
AWESOME_DIR = ROOT / "data" / "raw" / "awesome-ruankao" / "真题" / "信息系统项目管理师"

TRACK = "gaoxiang"

_PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-∶﹕「」『』【】〔〕]")
_QUOTES = re.compile(r"[\"'“”‘’`´〝〞〟＂＇]")


def fingerprint(text: str) -> str:
    """题干归一化指纹（区分空位角色）。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*不作答\s*[)）]", "⊘", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    t = _QUOTES.sub("", t)
    t = _PUNCT.sub("", t)
    return t.lower()


def _load(name: str):
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# cnitpm docx 文件名 → 期次
CNITPM_TERM = {
    "2018a.docx": "2018年上半年",
    "2018b.docx": "2018年下半年",
    "2019a.docx": "2019年上半年",
}
# awesome md 目录/子目录 → 期次（awesome 的「2024年上半年」= 第 1 批次）
AWESOME_TERM = {
    "2021年上半年": "2021年上半年",
    "2021年下半年": "2021年下半年",
    "2024年上半年": "2024年上半年 第1批次",
    "2025年上半年": "2025年上半年 第2批次",
    "2026年上半年 第一批次": "2026年上半年 第一批次",
    "2026年上半年 第二批次": "2026年上半年 第二批次",
}


def build_anchors() -> dict[str, dict[str, int]]:
    """期次 → {题干指纹: 原卷题号}（两个权威来源合并）。"""
    anchors: dict[str, dict[str, int]] = defaultdict(dict)
    conflicts = 0
    if CNITPM_DIR.exists():
        ic = _load("import_cnitpm_docx")
        for f in sorted(CNITPM_DIR.glob("*.docx")):
            term = CNITPM_TERM.get(f.name)
            if not term:
                continue
            for q in ic.parse_docx(str(f)):
                k = fingerprint(q.get("stem") or "")
                if not k:
                    continue
                no = int(q["no"])
                if k in anchors[term] and anchors[term][k] != no:
                    conflicts += 1
                anchors[term].setdefault(k, no)
    if AWESOME_DIR.exists():
        iam = _load("import_awesome_md")
        for d in sorted(AWESOME_DIR.iterdir()):
            if not d.is_dir():
                continue
            for sub in ("", "第一批次", "第二批次"):
                f = (d / sub / "综合知识.md") if sub else (d / "综合知识.md")
                if not f.exists():
                    continue
                term = f"{d.name} {sub}" if sub else d.name
                paper_term = AWESOME_TERM.get(term)
                if not paper_term:
                    continue
                for q in iam.parse_md(f):
                    k = fingerprint(q.get("stem") or "")
                    if not k:
                        continue
                    no = int(q["no"])
                    if k in anchors[paper_term] and anchors[paper_term][k] != no:
                        conflicts += 1
                    anchors[paper_term].setdefault(k, no)
    if conflicts:
        print(f"⚠️ 锚点表内部冲突 {conflicts} 处（取先出现的）")
    return anchors


def main(apply: bool) -> None:
    anchors = build_anchors()
    print("锚点覆盖：" + " · ".join(f"{k} {len(v)}" for k, v in sorted(anchors.items())))
    changed = 0
    unresolved_total = 0
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        papers = session.scalars(
            select(Paper).where(Paper.subject_id == subject.id)
        ).all()
        for paper in sorted(papers, key=lambda p: (p.year or 0, p.name or "")):
            if "综合知识" not in (paper.name or ""):
                continue
            key = (paper.name or "").replace(" 综合知识", "").strip()
            amap = anchors.get(key)
            if not amap:
                continue
            section = session.scalar(
                select(PaperSection).where(PaperSection.paper_id == paper.id)
            )
            if section is None:
                continue
            rows = session.execute(
                select(PaperQuestion, Question)
                .join(Question, Question.id == PaperQuestion.question_id)
                .where(PaperQuestion.section_id == section.id)
                .order_by(PaperQuestion.sort)
            ).all()
            n_changed = 0
            unresolved: list[int] = []
            for _pq, q in rows:
                k = fingerprint(q.stem or "")
                want = amap.get(k)
                if want is None:
                    best = None
                    best_score = 0.0
                    for ak, ano in amap.items():
                        r = difflib.SequenceMatcher(None, k, ak, autojunk=False).ratio()
                        if r > best_score:
                            best_score = r
                            best = ano
                    if best is not None and best_score >= 0.92:
                        want = best
                    else:
                        unresolved.append(q.number)
                        continue
                if q.number != want:
                    q.number = want
                    n_changed += 1
            # 同号冲突 → 后面的往后挪
            by_no: dict[int, list] = defaultdict(list)
            for _pq, q in rows:
                by_no[q.number].append(q)
            for no, qs in sorted(by_no.items()):
                if len(qs) < 2:
                    continue
                qs.sort(key=lambda q: q.id)
                for i, q in enumerate(qs[1:], start=1):
                    q.number = no + i
                    print(f"     同号冲突：#{no} → 顺延到 #{q.number}")
            changed += n_changed
            unresolved_total += len(unresolved)
            print(
                f"[{key}] 改号 {n_changed} 道 / 共 {len(rows)} 题；"
                f"未定号 {len(unresolved)} {unresolved[:8]}"
            )
        if apply:
            session.commit()
    print(
        f"\n共改号 {changed} 道 · 未定号 {unresolved_total} 道"
        + ("（已落库）" if apply else "（dry-run，加 --apply 落库）")
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="落库（默认只审计）")
    args = ap.parse_args()
    main(args.apply)
