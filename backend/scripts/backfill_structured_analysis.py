"""离线批量预生成结构化解析（核心考点 / 易错点 / 选项逐项），写入 questions.structured_analysis。

参照 ruankao 练题台的「本地 AI 解析」思路：生成一次、做题时零等待。
幂等可续跑：只处理 structured_analysis 为空的题；失败不中断，最后汇总。

用法（backend 目录）：
  .venv/bin/python -I scripts/backfill_structured_analysis.py --limit 50
  .venv/bin/python -I scripts/backfill_structured_analysis.py --subject en2 --limit 200
  .venv/bin/python -I scripts/backfill_structured_analysis.py --question-id 123   # 单题重跑
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.llm import chat_complete  # noqa: E402
from app.core.paper_gen import _call_json  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.models import Module, Question, Subject  # noqa: E402

PROMPT = """你是考研（199 管理类联考 / 英语二）辅导老师。请为下面这道题写一份给学生的结构化精讲，
严格只输出 JSON（不要多余文字），字段：
{{
  "core": "核心考点，一句话，<=40字",
  "trap": "易错点/常见错误原因，一句话，<=60字，直接说学生为什么会选错",
  "options": {{"A": "该项对/错的点评，<=30字"{extra_keys}}}
}}

题目（{subject_label}·{module_label}{year_label}）：
题干：{stem}

选项：
{options}

正确答案：{answer}

已有解析（可参考，不要照抄）：{analysis}
"""


def _fmt_options(q: Question) -> str:
    opts = q.options or []
    if isinstance(opts, dict):
        return "\n".join(f"{k}. {v}" for k, v in opts.items())
    return "\n".join(f"{o.get('key')}. {o.get('text')}" for o in opts)


def _answer_label(q: Question) -> str:
    a = q.answer
    if isinstance(a, list):
        return "".join(str(x) for x in a)
    return str(a)


def build_messages(q: Question, module_label: str, subject_label: str) -> list[dict]:
    opts = q.options or []
    keys = [o.get("key") for o in opts if isinstance(o, dict)] if isinstance(opts, list) else list(opts.keys())
    extra_keys = ""
    if keys:
        # 首个 key 已在模板里，其余补齐占位
        extra_keys = "".join(f', "{k}": "该项对/错的点评，<=30字"' for k in keys[1:])
    user = PROMPT.format(
        subject_label=subject_label,
        module_label=module_label,
        year_label=f"· {q.year}年" if q.year else "",
        stem=(q.stem or "")[:1500],
        options=_fmt_options(q)[:1200],
        answer=_answer_label(q),
        analysis=(q.analysis or "无")[:800],
        extra_keys=extra_keys,
    )
    return [{"role": "system", "content": "只输出合法 JSON，不要任何其他文字。"},
            {"role": "user", "content": user}]


async def run(args) -> None:
    with SessionLocal() as s:
        stmt = select(Question).where(Question.structured_analysis.is_(None))
        if args.question_id:
            stmt = stmt.where(Question.id == args.question_id)
        if args.subject:
            stmt = (
                stmt.join(Module, Question.module_id == Module.id)
                .join(Subject, Module.subject_id == Subject.id)
                .where(Subject.code == args.subject)
            )
        stmt = stmt.order_by(Question.id).limit(args.limit)
        rows = s.scalars(stmt).all()
        print(f"待生成 {len(rows)} 题")
        cfg = get_llm_config(s)

        ok = fail = 0
        for i, q in enumerate(rows, 1):
            sub = s.get(Subject, q.module.subject_id) if q.module else None
            try:
                data = await _call_json(build_messages(q, q.module.name if q.module else "", sub.name if sub else ""), cfg)
                clean = {k: str(v)[:200] for k, v in data.items() if isinstance(v, str)}
                if isinstance(data.get("options"), dict):
                    clean["options"] = {k: str(v)[:120] for k, v in data["options"].items()}
                q.structured_analysis = clean
                s.commit()
                ok += 1
                print(f"[{i}/{len(rows)}] #{q.id} OK  {clean.get('core', '')[:30]}")
            except Exception as e:  # 单题失败不中断
                s.rollback()
                fail += 1
                print(f"[{i}/{len(rows)}] #{q.id} FAIL: {e}")
        print(f"完成：成功 {ok} · 失败 {fail}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--subject", default=None)
    ap.add_argument("--question-id", type=int, default=None)
    asyncio.run(run(ap.parse_args()))
