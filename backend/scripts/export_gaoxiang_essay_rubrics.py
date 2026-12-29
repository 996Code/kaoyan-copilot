"""导出高项论文的**评分细则（rubric）** → fixtures（随 git 走）。

背景（2026-12-18）
------------------
`scripts/build_gaoxiang_essay_rubric.py` 用规则（+ LLM 兜底）把每篇论文的
「写作要点」拆成**逐条采分点**（`q.raw.rubric_text` / `q.raw.rubric_points`），
报告页的 AI 批改据此逐条给分。

问题：rubric 只写在 **DB** 里 —— 重建论文卷（`fix_gaoxiang_essay_papers.py`）
会把题目整批换掉，rubric 随之全丢，重新生成要再花一次 LLM。

解法：rubric **固化进 fixture**（`itpm_essay_rubrics.json`），重建脚本按
「题面 + 参考答案指纹」回填 —— 同一道题不管重建多少次，细则都在。

用法（backend 目录）：
    .venv/bin/python -I scripts/export_gaoxiang_essay_rubrics.py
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

OUT = Path(__file__).resolve().parent / "fixtures" / "itpm_essay_rubrics.json"
TRACK = "gaoxiang"
MODULE_CODE = "gx_essay"


def main() -> None:
    out: dict[str, dict] = {}
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        mod = session.scalar(
            select(Module).where(Module.subject_id == subject.id, Module.code == MODULE_CODE)
        )
        qs = session.scalars(select(Question).where(Question.module_id == mod.id)).all()
        n_have = n_skip = 0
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
                "note": q.source_note,
            }
            n_have += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps({"schema": 1, "rubrics": out}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"导出 rubric {n_have} 条 → {OUT}（跳过 {n_skip} 条无 rubric 的题）")


if __name__ == "__main__":
    main()
