"""导出软考四科（分析师 / 架构师 / 网规师 / 规管师）的**评分细则（rubric）** → fixture。

背景（2026-12-25）
------------------
软考四科的主观题（案例分析 / 论文）也有逐条采分点 rubric
（`q.raw.rubric_text` / `q.raw.rubric_points`，由
`scripts/build_soft_exam_rubrics.py` 用规则 + LLM 生成）——
AI 批改（`app/core/auto_grade.py`）据此逐条给分，而不是笼统地打个总分。

问题：这些 rubric 只写在 **DB** 里。软考管线（`app/core/soft_pipeline.py`）
的案例卷重建步骤（`rebuild_soft_case_papers.py`）会把该卷的 Question 行
**整批删掉重建** → rubric 随之全丢，再生成要再花一次 LLM。

解法（与高项同构）：rubric **固化进 fixture**（`soft_rubrics.json`），
重建脚本按「题面 + 参考答案 + 满分」指纹回填 —— 同一道题重建多少次，细则都在。

指纹取「题面 + 答案」归一化后的哈希（`app/core/rubric_store.rubric_fingerprint`）
—— 同一道题重建多少次，指纹不变；题面/答案被清洗过（换行、空格差异），
指纹就变 → 旧细则自然失效，不会挂错题。

**实测**：现库 653 条 rubric（架构师 340 / 网规师 226 / 规管师 87），
按指纹在「从零重导的库」里 **653/653 全部命中** —— 重建不丢细则。

用法（backend 目录）：
    .venv/bin/python -I scripts/export_soft_rubrics.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.rubric_store import rubric_fingerprint  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

OUT = Path(__file__).resolve().parent / "fixtures" / "soft_rubrics.json"
CODES = ("analyst", "architect", "network", "planner")


def main() -> None:
    out: dict[str, dict] = {}
    n_have = n_skip = 0
    with SessionLocal() as session:
        for code in CODES:
            subject = session.scalar(select(Subject).where(Subject.code == code))
            if subject is None:
                print(f"[{code}] 科目不存在，跳过")
                continue
            mods = session.scalars(
                select(Module).where(Module.subject_id == subject.id)
            ).all()
            if not mods:
                continue
            qs = session.scalars(
                select(Question).where(Question.module_id.in_([m.id for m in mods]))
            ).all()
            n_code = 0
            for q in qs:
                raw = q.raw or {}
                text = raw.get("rubric_text")
                if not text:
                    n_skip += 1
                    continue
                fp = rubric_fingerprint(q.stem or "", q.answer or "", q.score)
                if not fp:
                    n_skip += 1
                    continue
                out[fp] = {
                    "rubric_text": text,
                    "rubric_points": raw.get("rubric_points") or [],
                    "subject": code,
                    "note": q.source_note,
                }
                n_have += 1
                n_code += 1
            print(f"[{code}] 导出 rubric {n_code} 条")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps({"schema": 1, "rubrics": out}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    size = OUT.stat().st_size / 1024
    print(f"导出 rubric {n_have} 条 → {OUT}（{size:.0f}K，跳过 {n_skip} 条无 rubric 的题）")


if __name__ == "__main__":
    main()
