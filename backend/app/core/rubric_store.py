"""评分细则（rubric）的**持久化**（DB ↔ fixture）。

背景（2026-12-18）
------------------
高项的主观题是案例分析与论文，AI 批改需要**逐条采分点**（`q.raw.rubric_text` /
`q.raw.rubric_points`）。这些细则由 `scripts/build_gaoxiang_case_rubric.py` /
`scripts/build_gaoxiang_essay_rubric.py` 用规则 + LLM 生成。

但这些卷会被**整批重建**（`fix_gaoxiang_case_papers.py` /
`fix_gaoxiang_mock_case_papers.py` / `fix_gaoxiang_essay_papers.py` 换掉所有
Question 行）→ 写在 DB 上的 rubric 全丢，再生成要再花一次 LLM。

所以 rubric 必须**跟着题目走**，而不是跟着 DB 行走：
  * 出库：`scripts/export_gaoxiang_case_rubrics.py` → `itpm_case_rubrics.json`
           `scripts/export_gaoxiang_essay_rubrics.py` → `itpm_essay_rubrics.json`
  * 入库：重建脚本按**题面 + 参考答案指纹**回填。

指纹取「题面 + 答案」归一化后的哈希 —— 同一道题重建多少次，指纹不变；
题目变了（题面/答案被清洗过）指纹就变 → 旧细则自然失效，不会挂错题。
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

_FIXTURES = Path(__file__).resolve().parents[2] / "scripts" / "fixtures"

# 归一化时丢掉的字符：空白 + 标点（题面里「，」「、」的差别不该导致指纹变化）
_PUNCT_RE = re.compile(r"[\s　，,。．.、；;：:！!？?（）()【】\[\]「」“”\"'’‘—－\-_/]+")

# 细则 fixture：按**模块**分开（案例与论文的题面/答案形态完全不同，
# 混在一张表里虽然指纹不会撞，但导出/回填的语义会糊）
RUBRIC_FIXTURES = {
    "case": _FIXTURES / "itpm_case_rubrics.json",
    "essay": _FIXTURES / "itpm_essay_rubrics.json",
    # 软考四科（分析师/架构师/网规师/规管师）的细则**混在一张表**里：
    # 这四科的案例/论文题面形态彼此高度相似（都是「说明…的原因」这类），
    # 分表反而要维护 8 个文件；指纹本身带满分与答案，撞车概率极低。
    "soft": _FIXTURES / "soft_rubrics.json",
}


def rubric_fingerprint(stem: str, answer: str, score: float | None = None) -> str:
    """题面 + 参考答案（+ 满分）→ 稳定指纹（空则返回 ''）。

    **满分要参与指纹**：同一道大题可能同时出现在「模拟题」和「章节练习」两个
    候选池里（上游就是同一份题），但两个池里这道大题的小问分值分配不同
    （比如 6.2 分 vs 10 分）—— 采分点是按分值拆的，混用会让其中一道题
    被按另一道的分值上限判分。不带分值就会撞车（实测 9 对）。
    """
    s = _PUNCT_RE.sub("", (stem or "") + "||" + (answer or ""))
    if len(s) < 8:
        return ""
    if score is not None:
        s += f"||{round(float(score), 1)}"
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def load_rubrics(kind: str = "case") -> dict[str, dict]:
    """读固化下来的 rubric（文件不存在 → 空 dict）。"""
    path = RUBRIC_FIXTURES.get(kind)
    if path is None or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    return data.get("rubrics") or {}


def attach_rubric(
    raw: dict | None,
    stem: str,
    answer: str,
    score: float | None = None,
    rubrics: dict[str, dict] | None = None,
    kind: str = "case",
):
    """把匹配到的 rubric 挂进 `raw`（原地修改并返回）。

    `kind` 决定查哪张表：案例 `"case"` / 论文 `"essay"` / 软考四科 `"soft"`。
    """
    r = dict(raw or {})
    if r.get("rubric_text"):
        return r  # 已有细则 → 不覆盖
    table = rubrics if rubrics is not None else load_rubrics(kind)
    if not table:
        return r
    fp = rubric_fingerprint(stem, answer, score)
    hit = table.get(fp)
    if not hit:
        return r
    if hit.get("rubric_text"):
        r["rubric_text"] = hit["rubric_text"]
    if hit.get("rubric_points"):
        r["rubric_points"] = hit["rubric_points"]
    return r


def backfill_soft_rubrics(session, codes=("analyst", "architect", "network", "planner")) -> int:
    """按「题面 + 答案 + 满分」指纹，给软考四科的主观题**兜底回填**细则。

    为什么需要这一步（而不是只在重建脚本里 attach）
    ------------------------------------------------
    指纹取的是**最终落库的文本**。软考管线的顺序是：
    重建案例/论文卷 → 清洗页噪声/厂商水印/上游元数据。
    清洗会改写答案里的换行/空行（例：`#### 参考答案\\n\\n正文` → `\\n正文`），
    于是「重建时算出的指纹」与「fixture 里按清洗后文本算出的指纹」不一致 →
    重建时 attach 命不中。

    所以再扫一遍全库（指纹用**当前**文本算），把漏掉的补上。
    已有细则的题不覆盖（`attach_rubric` 里 `rubric_text` 存在即返回）。

    返回回填条数。
    """
    from sqlalchemy import select

    from app.models import Module, Question, Subject

    table = load_rubrics("soft")
    if not table:
        return 0
    subjects = {
        s.id: s.code
        for s in session.scalars(select(Subject).where(Subject.code.in_(codes))).all()
    }
    if not subjects:
        return 0
    mods = [
        m.id
        for m in session.scalars(select(Module)).all()
        if m.subject_id in subjects
    ]
    if not mods:
        return 0
    filled = 0
    for q in session.scalars(
        select(Question).where(Question.module_id.in_(mods))
    ).all():
        raw = q.raw or {}
        if raw.get("rubric_text"):
            continue
        new_raw = attach_rubric(
            raw, q.stem or "", q.answer or "", q.score, rubrics=table, kind="soft"
        )
        if new_raw.get("rubric_text") and not raw.get("rubric_text"):
            q.raw = new_raw
            filled += 1
    if filled:
        session.commit()
    return filled
