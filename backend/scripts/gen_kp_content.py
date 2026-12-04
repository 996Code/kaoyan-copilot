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
PROMPT_GX = """你是软考高级「信息系统项目管理师」辅导老师。
下面给出 {n} 个考点标题（可能带「章 / 节」路径前缀，正文只讲考点本身）。

【版本红线】内容必须以《信息系统项目管理师教程》第 4 版（清华大学出版社 2023，基于 PMBOK 第七版与 2023 年新考试大纲）为唯一依据：
- 过程数、输入输出、ITTO 采用第 4 版口径；绩效域考点必须讲 8 大绩效域（干系人/团队/开发方法与生命周期/规划/项目工作/交付/测量/不确定性）与价值交付系统；
- 严禁混入旧版第 3 版教程 / PMBOK 第六版的过时表述；新旧口径冲突时一律以第 4 版为准。

为每个考点写一份考前速览讲解，markdown 格式，300-500 字，结构固定（不要输出考点名标题行）：
**是什么**：一两句定义。
**核心要点**：- 开头的 3-5 条要点（最常考的细分内容、数字/口诀优先）。
**怎么考**：一两句——常见题型与设错角度（结合近两年机考批次真题风格）。

严格只输出 JSON：[{{"name": "考点原名（一字不差）", "content": "上述markdown"}}, ...]

考点列表：
{names}
"""

PROMPT_KY = """你是全国硕士研究生招生考试管理类联考（199 管综：数学/逻辑/写作）与英语（二）的辅导老师。
下面给出 {n} 个考点标题。为每个考点写一份考前速览讲解，markdown 格式，300-500 字，结构固定（不要输出考点名标题行）：
**是什么**：一两句定义（以最新联考考纲与主流教材口径为准）。
**核心要点**：- 开头的 3-5 条要点（最常考的细分内容、公式/秒杀技巧优先）。
**怎么考**：一两句——常见题型与设错角度。

严格只输出 JSON：[{{"name": "考点原名（一字不差）", "content": "上述markdown"}}, ...]

考点列表：
{names}
"""


def prompt_for(subject_code, n, names):
    tpl = PROMPT_GX if subject_code == "gaoxiang" else PROMPT_KY
    return tpl.format(n=n, names=names)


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
                    [{"role": "user", "content": prompt_for(args.subject or "mixed", len(batch), names)}],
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
