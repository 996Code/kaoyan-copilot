"""给高项「案例分析」里**没有参考答案**的小问补一份参考答案（LLM 生成，结果固化进 fixture）。

背景（2026-12-17）：
  案例 fixture 重建后仍有 7 个小问没有参考答案 —— 它们的上游（md 原文 /
  结构化题库）**本来就没有答案**：
    * 2021 上半年 试题3 小问2/3：md 的「参考答案」只给了问题1、问题4；
    * 2025 上半年 试题2 小问1/2/3：计算题（单代号网络图 / 指派问题 / 关键路径），
      费用矩阵在原卷是图片，md 完全没有答案；
    * 2026 上半年 第二批次 试题1 小问2（绩效域）、试题2 小问1（补充表格）：
      md 的参考答案块是空的。

  与「解析器把答案丢了」不同（那个已由 case_split.distribute_answers 修好），
  这里补的是**上游根本没有**的答案 —— 用 LLM 按软考教程口径生成一份
  **采分点框架**，写回 fixture，随 git 走。

  计算题拿不到原表 → 生成的是「方法 + 步骤 + 采分点」，不编造具体数值；
  分析题生成的是「分条采分点」，措辞对齐项目管理教材术语。

用法（backend 目录）：.venv/bin/python -I scripts/fill_gaoxiang_case_answers.py [--dry]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "itpm_cases.json"

SYSTEM = (
    "你是软考信息系统项目管理师（高项）案例分析阅卷老师。"
    "给你一道案例分析小问，请写出这一问的**参考答案（采分点框架）**。"
    "要求：\n"
    "1. 用分条编号列出采分点，每条一句话，控制在 6~12 条；\n"
    "2. 术语必须对齐《信息系统项目管理师教程》（第4版）与项目管理知识体系"
    "（整合/范围/进度/成本/质量/资源/沟通/风险/采购/干系人管理）；\n"
    "3. 结合题干给出的具体事实推理，不要背条目；\n"
    "4. 如果这一问需要原卷表格里的数据才能算出具体数值（计算题、填表题），"
    "**不要编造数字**，改为给出：解题方法（公式/步骤）、需要用到的表格字段、"
    "以及最终应写出的结论形式，并在开头用一行说明「本问需结合原卷表格数据计算」；\n"
    "5. 只输出参考答案本身，不要输出解题过程或与题目无关的话。"
)


def _todo_items(payload: dict) -> list[tuple[str, int, int, dict]]:
    """[(期次, 大题序号(0-based), 小问序号(0-based), 小问)] —— 待补答案的小问。"""
    out: list[tuple[str, int, int, dict]] = []
    for term, groups in (payload.get("terms") or {}).items():
        for gi, g in enumerate(groups):
            for si, sq in enumerate(g.get("sub_questions") or []):
                if not (sq.get("answer") or "").strip():
                    out.append((term, gi, si, sq))
    return out


def _user_prompt(term: str, group: dict, sq: dict) -> str:
    bg = (group.get("background") or "").strip()
    parts = [f"期次：{term}", f"大题：{group.get('title') or ''}"]
    if bg:
        parts.append(f"案例背景：\n{bg}")
    parts.append(f"小问{sq.get('label') or ''}：\n{(sq.get('text') or '').strip()}")
    return "\n\n".join(parts)


def main(dry: bool) -> None:
    if not _FIXTURE.exists():
        print(f"缺少 fixture：{_FIXTURE}（先跑 scripts/build_gaoxiang_case_fixture.py）")
        return
    payload = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    todo = _todo_items(payload)
    if not todo:
        print("没有缺参考答案的小问")
        return
    print(f"待补 {len(todo)} 个小问的参考答案")

    import asyncio

    from app.core.db import SessionLocal
    from app.core.llm import chat_complete
    from app.core.settings_store import get_llm_config

    with SessionLocal() as session:
        cfg = get_llm_config(session)

    async def run() -> None:
        for term, gi, si, sq in todo:
            group = payload["terms"][term][gi]
            user = _user_prompt(term, group, sq)
            try:
                text = await chat_complete(
                    [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": user}],
                    cfg,
                    temperature=0.3,
                )
            except Exception as exc:  # 网络/模型异常 → 跳过，不阻断其余
                print(f"  {term} {group.get('title')} {sq.get('label')} 生成失败：{exc}")
                continue
            text = (text or "").strip()
            if not text:
                print(f"  {term} {group.get('title')} {sq.get('label')} 返回空")
                continue
            sq["answer"] = text
            sq["answer_source"] = "llm"
            print(f"  {term} {group.get('title')} {sq.get('label')}：{len(text)} 字")

    asyncio.run(run())

    if dry:
        print("（dry-run，未写入）")
        return
    _FIXTURE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"已更新 {_FIXTURE}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    main(args.dry)
