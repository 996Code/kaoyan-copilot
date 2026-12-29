"""高项裁决表落库（按 **期次 + 题干指纹**）：
  * 题号会随聚类漂移 → 「期次|题号」作废（实测 35 条里 23 条漂移）；
  * 题干指纹稳定 → 用它匹配；
  * **必须再按期次限定** —— 模拟卷（章节练习）里可能有题面一字不差的题
    （实测 2020 下半年「软件测试」那题在「章节练习」里也有），不能误改；
  * 命中多题（同题多副本）→ 全部改成裁决答案（它们本就该一致）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "gaoxiang_answer_verdicts.json"

PUNCT = re.compile(r"[，,。．.、；;：:！!？?\"'《》〈〉·…—\-]")


def fingerprint(text: str) -> str:
    """与 `rebuild_gaoxiang_objective_papers.py` 同口径的题干指纹。"""
    t = re.sub(r"[\s　]+", "", text or "")
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"[（(]\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*\d{1,3}\s*[)）]", "◻", t)
    t = re.sub(r"[（(]\s*[^（()）]{0,14}\s*[)）]", "◻", t)
    t = re.sub(r"[()（）]", "", t)
    return PUNCT.sub("", t).lower()


def main(dry: bool) -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    verdicts = data.get("verdicts") or {}
    changed = missed = 0
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.code == "gaoxiang"))
        mod_ids = list(
            session.scalars(
                select(Module.id).where(Module.subject_id == subject.id)
            ).all()
        )
        rows = session.scalars(
            select(Question).where(
                Question.module_id.in_(mod_ids), Question.qtype == "single_choice"
            )
        ).all()
        by_fp: dict[str, list[Question]] = {}
        for q in rows:
            by_fp.setdefault(fingerprint(q.stem or ""), []).append(q)

        for key, v in verdicts.items():
            term, _no = key.split("|", 1)
            fp = v.get("fingerprint")
            want = v["answer"]
            if not fp:
                print(f"  [SKIP] {key}: 裁决条目缺 fingerprint")
                missed += 1
                continue
            cands = [
                q for q in by_fp.get(fp, [])
                if (q.raw or {}).get("term") == term
            ]
            if not cands:
                print(f"  [MISS] {key}: 期次「{term}」下没有该指纹的题")
                missed += 1
                continue
            for q in cands:
                if q.answer == want:
                    continue
                raw = dict(q.raw or {})
                raw["answer_verdict"] = {
                    "old": q.answer, "final": want,
                    "reason": v.get("reason"), "source": v.get("source"),
                    "date": v.get("date", "2026-12-26"),
                }
                raw.pop("answer_disputed", None)
                q.raw = raw
                q.answer = want
                changed += 1
                print(f"  [APPLY] {key} id={q.id} no={q.number}: "
                      f"{raw['answer_verdict']['old']} → {want}")
        if not dry:
            session.commit()
    print(f"\n裁决 {len(verdicts)} 条：改动 {changed} 题，未命中 {missed} 条")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
