"""批量生成考点讲解内容（考研 + 高项两域通用），写入 knowledge_points.description。

考点此前只有大纲标题；本脚本按 8 个考点一批调 LLM 生成短讲解
（定义 / 核心要点 / 考法提示，300-500 字 markdown），幂等可续跑。

用法（backend 目录）：
  .venv/bin/python scripts/gen_kp_content.py --subject gaoxiang --limit 200
  .venv/bin/python scripts/gen_kp_content.py            # 全部空内容考点
"""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_gen import _call_json  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.models import KnowledgePoint, Module, Subject  # noqa: E402

BATCH = 8
PROMPT = """你是考研（199 管综/英语二）与软考（信息系统项目管理师）辅导老师。
下面给出 {n} 个考点标题（可能带「章 / 节」或「章>节」路径前缀，正文只讲考点本身）。
为每个考点写一份考前速览讲解，markdown 格式，300-500 字，结构固定：

### {{考点名}}
**是什么**：一两句定义。
**核心要点**：- 开头的 3-5 条要点（最常考的细分内容、数字/口诀优先）。
**怎么考**：一两句——常见题型与设错角度。

严格只输出 JSON：[{{"name": "考点原名（一字不差）", "content": "上述markdown"}}, ...]

考点列表：
{names}
"""


async def run(args) -> None:
    with SessionLocal() as s:
        stmt = (
            select(KnowledgePoint)
            .join(Module, KnowledgePoint.module_id == Module.id)
            .join(Subject, Module.subject_id == Subject.id)
            .where(KnowledgePoint.description.is_(None))
            .order_by(KnowledgePoint.id)
        )
        if args.subject:
            stmt = stmt.where(Subject.code == args.subject)
        rows = s.scalars(stmt).all()
        if args.limit:
            rows = rows[: args.limit]
        print(f"待生成考点 {len(rows)} 个（批 {BATCH}）")
        cfg = get_llm_config(s)

        ok = fail = 0
        for i in range(0, len(rows), BATCH):
            batch = rows[i : i + BATCH]
            names = "\n".join(f"{j+1}. {k.name}" for j, k in enumerate(batch))
            try:
                data = await _call_json(
                    [{"role": "user", "content": PROMPT.format(n=len(batch), names=names)}],
                    cfg, temperature=0.3,
                )
                # 容错：LLM 可能返回 {"items": [...]} 或单对象
                if isinstance(data, dict):
                    data = data.get("items") or data.get("list") or data.get("results") or [data]
                by_name = {}
                for item in data if isinstance(data, list) else []:
                    if isinstance(item, dict) and item.get("name") and item.get("content"):
                        by_name[str(item["name"]).strip()] = str(item["content"])[:2000]
                hit = 0
                for k in batch:
                    c = by_name.get(k.name.strip())
                    if c:
                        k.description = c
                        hit += 1
                s.commit()
                ok += hit
                fail += len(batch) - hit
                print(f"[{i + len(batch)}/{len(rows)}] 本批 {len(batch)} · 命中 {hit}")
            except Exception as e:
                s.rollback()
                fail += len(batch)
                print(f"[{i + len(batch)}/{len(rows)}] 批失败: {e}")
        print(f"完成：成功 {ok} · 未命中/失败 {fail}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--subject", default=None)
    ap.add_argument("--limit", type=int, default=None)
    asyncio.run(run(ap.parse_args()))
