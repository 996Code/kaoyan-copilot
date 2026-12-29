"""修高项域的**模块错位**：模块名与实际装载的教程章对不上。

背景（2026-12-17，体检发现）：
  高项 24 个教程章模块（gx_c01..gx_c24）的 code 是按 bank 题库里
  「chapter 首次出现顺序」分配的，但后来数据源变动（新增章节 / 删章节），
  **模块名整体落后了一位**，导致：
    * gx_c17「项目干系人管理」是空的（题都在 gx_c18 里）；
    * gx_c18 名字叫「项目干系人管理」但装的是「项目绩效域」的题；
    * gx_c19..gx_c24 同理依次错位；
    * 考点（KnowledgePoint）也挂错模块 —— 161 个高项考点里 38 个
      首段与所在模块名不符（例：「项目绩效域 / 交付绩效域」挂在「项目干系人管理」模块下）。
  后果：用户在高项「专项练习」里选「项目绩效域」，抽出来的却是项目干系人的题；
  「考点掌握」页的考点分布也整体错位。

另一个错位：**gx_mock（模拟密卷）**里装着 69 道「项目干系人管理」章节题 ——
它们是教程章节题，被误挂进了模拟卷模块。

修法（幂等，带 --dry）：
  1. 以 bank 题库的 canonical 章节顺序为准（gx_c01..gx_c24 ↔ 章节名一一对应）；
  2. 按题目 raw.module 的章节首段，把题迁到正确的模块；
  3. 把「模拟密卷 / 历年真题 / 章节练习」等非章节题的模块归位：
       * 章节练习（章节题）→ 对应的 gx_cNN 教程章模块；
       * 押题密卷 / 综合知识模拟题 → gx_mock（模拟密卷）；
       * 真题 → gx_real（历年真题）；
  4. 考点按**名字首段**归位到同名模块（同名多个时取 code 序最大的那个，
     因为错位修复后 gx_c17 才是正确的「项目干系人管理」）；
  5. 模块重命名：gx_c17..gx_c24 的 name 改成 canonical 章节名
     （gx_c17 空模块直接改名，gx_c18+ 依次后移）。

用法（backend 目录）：.venv/bin/python -I scripts/fix_gaoxiang_module_align.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    KnowledgePoint, Module, Question, Subject, question_knowledge_point,
)

TRACK = "gaoxiang"
_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm.json"

# 非章节的题（卷名 / 押题密卷 / 模拟题）→ 归位目标
GENERIC_CHAPTERS = {"历年真题", "模拟密卷"}
# 章节题（来自「章节练习」科目的题）按其 module 首段归教程章


def norm_chapter(module: str | None) -> str:
    """module 全路径 → 一级教程章名；卷名/年份/《》/英文 id 返回空。"""
    first = (module or "").split(" / ")[0].strip()
    if (
        not first
        or first in GENERIC_CHAPTERS
        or re.match(r"\d{4}年", first)
        or first.startswith("《")
        or not re.search(r"[一-鿿]", first)
    ):
        return ""
    return first


def canonical_chapters() -> list[str]:
    """bank 题库里教程章的首次出现顺序（= 官方教程章节顺序）。"""
    bank = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    out: list[str] = []
    seen: set[str] = set()
    for q in bank.get("choices", []):
        name = norm_chapter(q.get("module"))
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def main(dry: bool) -> None:
    chapters = canonical_chapters()
    if len(chapters) != 24:
        print(f"canonical 章节数异常：{len(chapters)}（应为 24）")
        return
    code_of: dict[str, str] = {name: f"gx_c{i:02d}" for i, name in enumerate(chapters, 1)}

    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        if subject is None:
            print("没找到高项科目")
            return
        mods = {
            m.code: m
            for m in session.scalars(
                select(Module).where(Module.subject_id == subject.id)
            ).all()
        }
        # 目标：模块 code → 该 code 该承载的章节名
        target_name = {code_of[name]: name for name in chapters}

        # ---- 1) 重命名模块（把名字改成 canonical 章节名） ----
        renamed = 0
        for code, want in target_name.items():
            m = mods.get(code)
            if m is None:
                continue
            if m.name != want:
                print(f"  模块 {code}: 「{m.name}」→「{want}」")
                m.name = want
                renamed += 1
        # 模拟卷模块的题其实是章节题 → 迁到对应章节模块
        mock_mod = mods.get("gx_mock")
        real_mod = mods.get("gx_real")
        case_mod = mods.get("gx_case")
        essay_mod = mods.get("gx_essay")

        # ---- 2) 题目按 raw.module 章节首段归位 ----
        # 只处理**客观题**（单选）：案例/论文是主观题，模块是 gx_case/gx_essay，
        # 与「章节首段」无关（它们的 raw.module 为空，靠 term 里的「模拟试题」
        # 字样判断会误把案例大题迁到模拟卷模块）。
        moved = Counter()
        for m in mods.values():
            for q in session.scalars(
                select(Question).where(Question.module_id == m.id)
            ).all():
                if q.qtype != "single_choice":
                    continue
                raw = q.raw or {}
                chapter = norm_chapter(raw.get("module"))
                term = (raw.get("term") or "")
                stype = raw.get("source_type")
                if chapter:
                    # 教程章节题 → 对应章节模块
                    want_code = code_of.get(chapter)
                    want = mods.get(want_code) if want_code else None
                    if want is None:
                        continue
                elif stype == "real":
                    want = real_mod
                elif "章节练习" in term or "模拟" in term or "押题" in term:
                    # 章节练习 / 模拟题 / 押题密卷 → 模拟卷模块
                    want = mock_mod
                else:
                    continue
                if want is None or want.id == q.module_id:
                    continue
                q.module_id = want.id
                moved[(m.code, want.code)] += 1
        for (a, b), n in moved.most_common():
            print(f"  题迁移 {a} → {b}: {n} 道")

        # ---- 3) 考点按名字首段归位 ----
        by_name: dict[str, list[Module]] = {}
        for m in mods.values():
            by_name.setdefault(m.name, []).append(m)
        kp_moved = 0
        for kp in session.scalars(
            select(KnowledgePoint).where(
                KnowledgePoint.module_id.in_([m.id for m in mods.values()])
            )
        ).all():
            first = kp.name.split(" / ")[0].strip()
            cands = by_name.get(first) or []
            if not cands:
                continue
            # 同名多个（曾出现「项目干系人管理」两个模块）→ 取 code 序最大者
            want = max(cands, key=lambda m: m.code)
            if want.id == kp.module_id:
                continue
            kp.module_id = want.id
            kp_moved += 1
        print(f"  考点归位 {kp_moved} 个")

        # ---- 4) 题目的考点挂接按新模块修正（题迁了，关联的考点也要迁） ----
        # 题与考点是多对多（question_knowledge_point），迁题后原关联仍在，
        # 这里按「考点首段 == 题的章节首段」把明显错位的关联断开。
        broken = 0
        for q in session.scalars(
            select(Question).where(Question.module_id.in_([m.id for m in mods.values()]))
        ).all():
            chapter = norm_chapter((q.raw or {}).get("module"))
            if not chapter:
                continue
            for kid in session.scalars(
                select(question_knowledge_point.c.knowledge_point_id).where(
                    question_knowledge_point.c.question_id == q.id
                )
            ).all():
                kp = session.get(KnowledgePoint, kid)
                if kp is None:
                    continue
                first = kp.name.split(" / ")[0].strip()
                if first in (chapter, ""):
                    continue
                session.execute(
                    question_knowledge_point.delete().where(
                        question_knowledge_point.c.question_id == q.id,
                        question_knowledge_point.c.knowledge_point_id == kid,
                    )
                )
                broken += 1
        print(f"  断开错位考点挂接 {broken} 条")

        session.flush()
        print(f"模块改名 {renamed} 个；题目迁移 {sum(moved.values())} 道；考点归位 {kp_moved} 个")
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
