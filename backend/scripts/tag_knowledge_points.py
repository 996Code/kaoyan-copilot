"""给已有 AI 生成题批量补考点标注（LLM 按考点菜单选取挂 knowledge_points）。

适用：早期生成的 AI 卷（落库时还没有考点链路），或需要重标注的场景。
幂等：已有考点关联的题默认跳过（--force 重标）。用法：
  python -I scripts/tag_knowledge_points.py            # 补所有未标注的 AI 题
  python -I scripts/tag_knowledge_points.py 90         # 只补指定试卷
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.llm import chat_complete, llm_ready  # noqa: E402
from app.core.paper_gen import _call_json, _kp_menu, _link_kp  # noqa: E402
from app.core.settings_store import get_llm_config  # noqa: E402
from app.models import Question  # noqa: E402


async def tag_module_questions(session, qs: list[Question], menu: list[str], cfg) -> int:
    """一个模块的题打包一次 LLM 标注。"""
    lines = []
    for q in qs:
        stem = (q.stem or "")[:200].replace("\n", " ")
        lines.append(f"【题 {q.id}】{stem}")
    menu_txt = "、".join(menu) if menu else "（自拟规范考点名，如：数列/平面几何/词义辨析）"
    prompt = (
        "为下面每道题选一个最贴切的考点（kp）。"
        f"考点只能从这个菜单里选：{menu_txt}\n"
        + "\n".join(lines)
        + '\n\n严格输出 JSON 数组，按题序：[{"id": 题目id, "kp": "考点名"}]。只输出 JSON。'
    )
    data = await _call_json([{"role": "user", "content": prompt}], cfg, temperature=0.1)
    tagged = 0
    for item in data if isinstance(data, list) else []:
        try:
            qid, kp = int(item["id"]), str(item["kp"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        q = next((x for x in qs if x.id == qid), None)
        if q is None or not kp:
            continue
        if menu and kp not in menu:  # 不在菜单内：就近归一
            continue
        _link_kp(session, q, q.module_id, kp)
        tagged += 1
    return tagged


async def main(paper_id: int | None, force: bool) -> None:
    with SessionLocal() as session:
        cfg = get_llm_config(session)
        if not llm_ready(cfg):
            print("[tag] LLM 未配置")
            return
        stmt = select(Question).where(Question.source_note == "AI 生成")
        if paper_id:
            from app.models import PaperQuestion, PaperSection

            stmt = (
                stmt.join(PaperQuestion, PaperQuestion.question_id == Question.id)
                .join(PaperSection, PaperSection.id == PaperQuestion.section_id)
                .where(PaperSection.paper_id == paper_id)
            )
        qs = [q for q in session.scalars(stmt).all() if q.qtype == "single_choice"]
        if not force:
            qs = [q for q in qs if not q.knowledge_points]
        if not qs:
            print("[tag] 没有需要标注的题")
            return
        print(f"[tag] 待标注 {len(qs)} 题")
        menus = _kp_menu(session, "gz199")
        menus.update(_kp_menu(session, "en2"))
        total = 0
        # 按模块分批
        by_module: dict[int, list[Question]] = {}
        for q in qs:
            by_module.setdefault(q.module_id, []).append(q)
        for mod_id, mod_qs in by_module.items():
            mod = mod_qs[0].module
            menu = menus.get(mod.code, [])
            # 一次最多 30 题，防 prompt 过长
            for i in range(0, len(mod_qs), 30):
                batch = mod_qs[i : i + 30]
                n = await tag_module_questions(session, batch, menu, cfg)
                total += n
                session.commit()
                print(f"[tag] {mod.code} 批次 {i // 30 + 1}: 标注 {n}/{len(batch)}")
        print(f"[tag] 完成，共标注 {total} 题")


if __name__ == "__main__":
    pid = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else None
    force = "--force" in sys.argv
    asyncio.run(main(pid, force))
