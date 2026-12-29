"""修复被上游加密成 base64 的高项题干（乱码题）。

背景（2026-12-17）：
  上游题库 `xmgzxmgz/ruankao-cli` 有 120 道题的题干是 base64 乱码（如
  `B1dwOEfxOySzyA4JS3CtJYPEcFjk...`），**选项、答案、解析都是好的**。
  这些题分布在近 10 年的真题卷里（每卷 3~5 道）——考生点开就是一串乱码，
  直接影响可用性。乱码本身无法逆解（不是 base64+zlib/xor），
  但**解析正文的前半段通常就是原题干的关键句**（上游把「题干 + 选项串」一起
  塞进了 analysis），据此可确定性重建一部分，其余交给 LLM 按「选项+答案+解析」
  反推题干。

三类处理：
  A 类（解析含空位括号）：题干 = 解析前半段（把结尾选项串切掉）——**确定性**；
  B 类（解析含选项串但无空位）：题干 = 解析前半段 + 补「（ ）」——半确定性；
  C 类（解析不含选项串）：只能靠 LLM 依据选项/答案/解析重建。

用法（backend 目录）：
  .venv/bin/python -I scripts/fix_gaoxiang_garbled_stems.py --dry
  .venv/bin/python -I scripts/fix_gaoxiang_garbled_stems.py --only-deterministic
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.llm import chat_complete, llm_ready  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.models import Question, Subject  # noqa: E402
from app.models.catalog import Module  # noqa: E402

TRACK = "gaoxiang"
# 题干是长串 base64（无中文、无标点）→ 判定为乱码
GARBLED = re.compile(r"^[A-Za-z0-9+/=]{60,}$")
# 解析里选项串的起点：A. / A、
OPT_SPLIT = re.compile(r"(?:\s*[。；;]?\s*)([A-D])[.、]\s*\S")
BLANK = re.compile(r"[（(]\s*[)）]")

SYSTEM = (
    "你是软考（信息系统项目管理师）真题修复助手。"
    "给定一道题的四个选项、正确答案和参考解析（解析前半段通常包含原题干的关键句），"
    "请重建**原始题干**。"
    "要求：\n"
    "1. 只输出 JSON，形如 {\"stem\": \"重建后的题干\"}，不要 markdown 代码块、不要解释；\n"
    "2. 题干用中文原文表述，若题干原本有填空处，写成「（ ）」；\n"
    "3. 不要在题干里写出正确选项、不要复述选项列表、不要写解析；\n"
    "4. 题干要能独立成句、语义完整，长度与选项难度相称。\n"
)


def classify(q: Question) -> tuple[str, str]:
    """返回 (类别, 可用前缀)。类别 ∈ deterministic / near / llm"""
    ana = (q.analysis or "").strip()
    if not ana:
        return "llm", ""
    m = OPT_SPLIT.search(ana)
    prefix = (ana[: m.start()] if m else ana).strip()
    prefix = prefix.strip("。；;，, ").strip()
    if not prefix:
        return "llm", ""
    if BLANK.search(prefix):
        return "deterministic", prefix
    # 没有空位：把「翻译：」「参考译文」等前缀剥掉后，若剩余像题干就归 near
    core = re.sub(r"^(翻译[:：]|参考译文|【翻译】)", "", prefix).strip()
    if len(core) >= 12:
        return "near", core
    return "llm", prefix


def build_stem(q: Question, kind: str, prefix: str) -> str | None:
    if kind == "deterministic":
        return prefix
    if kind == "near":
        core = re.sub(r"^(翻译[:：]|参考译文|【翻译】)", "", prefix).strip()
        # 有些前缀以「（数据资产）是把…」开头 —— 括号里是**答案词**而非空位，
        # 要把答案词从题干里剥掉（否则等于把答案写进题干）。
        core = re.sub(r"^[（(]\s*[^）)]{1,20}\s*[)）]\s*(?=是|指|包括|用来|可以)", "", core).strip()
        # 上游把题干里的空位编号原样抄进了解析（「（73）」= 第 73 题的空位），
        # 要还原成通用的「（ ）」，否则同一道题会出现 4 个不同编号。
        core = re.sub(r"[（(]\s*\d{1,2}\s*[)）]", "（ ）", core)
        core = re.sub(r"(（\s*）){2,}", "（ ）", core)
        core = core.strip("（ ）")
        if not core:
            return None
        # 末尾已经带空位就保持，否则补一个让它成为选择题
        if not BLANK.search(core):
            core = core.rstrip("。；;") + "（ ）。"
        return core
    return None


async def llm_stems(rows: list[tuple[Question, str]], cfg: dict) -> dict[int, str]:
    out: dict[int, str] = {}
    for q, prefix in rows:
        opts = "\n".join(f"{o['key']}. {o['text']}" for o in (q.options or []))
        user = (
            f"选项：\n{opts}\n\n"
            f"正确答案：{q.answer}\n\n"
            f"参考解析：\n{(q.analysis or '')[:1200]}\n\n"
            "请重建题干，输出 {\"stem\": \"...\"}"
        )
        try:
            text = await chat_complete(
                [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                cfg,
                temperature=0.1,
                timeout=180,
            )
        except Exception as e:  # noqa: BLE001
            print(f"  LLM 失败 q={q.id}: {e}")
            continue
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            continue
        try:
            stem = json.loads(m.group(0)).get("stem", "").strip()
        except ValueError:
            continue
        if len(stem) < 6:
            continue
        out[q.id] = stem
    return out


async def main(dry: bool, only_det: bool) -> None:
    with SessionLocal() as session:
        subject = session.scalar(select(Subject).where(Subject.track == TRACK))
        qs = session.scalars(
            select(Question).where(
                Question.module_id.in_(
                    select(Module.id).where(Module.subject_id == subject.id)
                )
            )
        ).all()
        garbled = [q for q in qs if GARBLED.match((q.stem or "").strip())]
        print(f"高项乱码题 {len(garbled)} / {len(qs)}")

        det: list[tuple[Question, str]] = []
        near: list[tuple[Question, str]] = []
        llm: list[tuple[Question, str]] = []
        for q in garbled:
            kind, prefix = classify(q)
            (det if kind == "deterministic" else near if kind == "near" else llm).append((q, prefix))
        print(f"  确定性可还原（解析含空位）: {len(det)}")
        print(f"  半确定性（解析含选项串）  : {len(near)}")
        print(f"  需 LLM 重建               : {len(llm)}")

        fixed = 0
        for q, prefix in det + near:
            stem = build_stem(q, "deterministic" if q in [x[0] for x in det] else "near", prefix)
            if not stem:
                continue
            if q.stem != stem:
                q.stem = stem
                fixed += 1

        if llm and not only_det:
            cfg = get_llm_config(session)
            if not llm_ready(cfg):
                print("  LLM 未配置，跳过需 LLM 重建的部分")
            else:
                print(f"  调用 LLM 重建 {len(llm)} 道 …")
                out = await llm_stems(llm, cfg)
                for qid, stem in out.items():
                    q = next(x for x in garbled if x.id == qid)
                    q.stem = stem
                    fixed += 1

        print(f"  改写题干 {fixed} 道")
        if dry:
            session.rollback()
            print("（dry-run，未提交）")
        else:
            session.commit()
            print("已提交")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only-deterministic", action="store_true", help="只做解析可还原的，不调 LLM")
    args = ap.parse_args()
    asyncio.run(main(args.dry, args.only_deterministic))
