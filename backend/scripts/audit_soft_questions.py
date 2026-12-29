"""软考题库数据体检：把「学生看得见但答不了」的题挑出来。

体检项：
  1. 垃圾题面：stem 是「答案与解析」这类上游网页的标题/噪声
  2. 空选项：options 里四个 key 全是空串
  3. 截断孪生：同一份卷里两道相邻题，题面与选项完全一样
     （上游把「（ ）」之前的题干截掉了 —— 学生会看到两道一模一样的题）
  4. 多空标记：stem 里出现「（不作答）」，说明这道题其实是某组多空题的一空

用法（backend 目录）：
    .venv/bin/python -I scripts/audit_soft_questions.py
    .venv/bin/python -I scripts/audit_soft_questions.py --json out.json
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
from app.models import Paper, PaperQuestion, PaperSection, Question  # noqa: E402

_BLANK = re.compile(r"[（(]\s*\d{1,3}\s*[）)]")
_WS = re.compile(r"\s+")

# 上游网页抓取时混进来的「标题/噪声」题面
JUNK_STEMS = {
    "答案与解析",
    "答案解析",
    "试题分析",
    "参考答案",
    "（注意：原选项有误，现已修正）",
    "（注意：原选项有误）",
}


def norm_stem(text: str | None) -> str:
    return _WS.sub("", _BLANK.sub("（ ）", text or ""))


def norm_options(raw) -> str:
    if isinstance(raw, list):
        return "|".join(
            f"{o.get('key','')}={_WS.sub('', str(o.get('text','')))}" for o in raw if isinstance(o, dict)
        )
    if isinstance(raw, dict):
        return "|".join(f"{k}={_WS.sub('', str(v))}" for k, v in sorted(raw.items()))
    return _WS.sub("", str(raw or ""))


def option_texts(raw) -> list[str]:
    if isinstance(raw, list):
        return [str(o.get("text", "")) for o in raw if isinstance(o, dict)]
    if isinstance(raw, dict):
        return [str(v) for _, v in sorted(raw.items())]
    return []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()

    with SessionLocal() as s:
        rows = s.execute(
            select(PaperQuestion, Question, PaperSection, Paper)
            .join(Question, PaperQuestion.question_id == Question.id)
            .join(PaperSection, PaperQuestion.section_id == PaperSection.id)
            .join(Paper, PaperSection.paper_id == Paper.id)
        ).all()

        by_paper: dict[int, list] = defaultdict(list)
        for pq, q, sec, p in rows:
            by_paper[p.id].append((pq, q, sec, p))
        for lst in by_paper.values():
            lst.sort(key=lambda t: (t[2].sort or 0, t[0].sort or 0))

        report = {"junk_stem": [], "empty_options": [], "twin": [], "no_answer_marker": [], "missing_blank": []}

        for pid, items in by_paper.items():
            p = items[0][3]
            for pq, q, sec, _ in items:
                stem = (q.stem or "").strip()
                stem_core = _BLANK.sub("", stem).strip()
                opts = option_texts(q.options)

                if stem_core in JUNK_STEMS or len(stem_core) < 2:
                    report["junk_stem"].append(
                        {
                            "paper": p.name,
                            "qid": q.id,
                            "no": q.number,
                            "stem": stem[:80],
                            "opts": opts,
                        }
                    )
                elif opts and all(not t.strip() for t in opts):
                    report["empty_options"].append(
                        {"paper": p.name, "qid": q.id, "no": q.number, "stem": stem[:80]}
                    )
                elif not opts:
                    report["empty_options"].append(
                        {"paper": p.name, "qid": q.id, "no": q.number, "stem": stem[:80]}
                    )

                # 多空题：题面里应该有编号空位或「（不作答）」
                if "（不作答）" in stem or "(不作答)" in stem:
                    report["no_answer_marker"].append(
                        {"paper": p.name, "qid": q.id, "no": q.number, "stem": stem[:110]}
                    )
                # 应该有空的题面却一个空都没有（选项与题面对不上）
                if opts and "（" not in stem and "(" not in stem and stem:
                    report["missing_blank"].append(
                        {"paper": p.name, "qid": q.id, "no": q.number, "stem": stem[:110]}
                    )

            # 截断孪生：相邻两题题面 + 选项完全一致
            for i in range(len(items) - 1):
                (_, q1, _, _), (_, q2, _, _) = items[i], items[i + 1]
                if norm_stem(q1.stem) == norm_stem(q2.stem) and norm_options(q1.options) == norm_options(
                    q2.options
                ):
                    report["twin"].append(
                        {
                            "paper": p.name,
                            "paper_id": pid,
                            "a": {"qid": q1.id, "no": q1.number, "ans": q1.answer, "src": q1.source_note},
                            "b": {"qid": q2.id, "no": q2.number, "ans": q2.answer, "src": q2.source_note},
                            "stem": (q1.stem or "")[:110],
                        }
                    )

    print("=" * 72)
    for k, v in report.items():
        print(f"{k:16s} {len(v)}")

    print("\n--- 垃圾题面 ---")
    for r in report["junk_stem"][:40]:
        print(f"  [{r['paper']}] qid={r['qid']} no={r['no']} stem={r['stem']!r} opts={r['opts']}")
    print("\n--- 空选项 ---")
    for r in report["empty_options"][:40]:
        print(f"  [{r['paper']}] qid={r['qid']} no={r['no']} stem={r['stem']!r}")
    print("\n--- 截断孪生（相邻同题面） ---")
    for r in report["twin"]:
        print(
            f"  [{r['paper']}] #{r['a']['no']}({r['a']['qid']},{r['a']['ans']}) vs "
            f"#{r['b']['no']}({r['b']['qid']},{r['b']['ans']}) | {r['stem']!r}"
        )
    print("\n--- 题面无空位标记（可能选项与题面脱节） ---")
    for r in report["missing_blank"][:30]:
        print(f"  [{r['paper']}] qid={r['qid']} no={r['no']} {r['stem']!r}")
    print("\n--- 含（不作答）标记 ---")
    for r in report["no_answer_marker"][:30]:
        print(f"  [{r['paper']}] qid={r['qid']} no={r['no']} {r['stem']!r}")

    if args.json:
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写出 {args.json}")


if __name__ == "__main__":
    main()
