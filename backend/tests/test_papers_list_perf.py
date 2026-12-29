"""试卷列表接口的性能与口径回归（`app/api/papers.py` + `app/core/paper_choice.py`）。

**背景（2026-12-22，页面截图评审）**
公考域的行测有 **736 张卷**，列表页 `/api/papers?subject=xingce` 原本要
**7.7 秒**（逐卷调 `paper_units()`，每卷 3 次 SQL）→ 移动端页面白屏十几秒，
用户体感=「卡死」。

修法两条：
  1. **只对有选做分区的卷算候选单元**（行测/申论一张都没有 → 白干）；
  2. **批量取**（`paper_units_bulk`：736×3 次查询 → 2 次）。

所以这里钉死：
  * 批量版与逐卷版**结果完全一致**（不能因为优化算错卷面分）；
  * 有选做分区的卷**必须**能算出候选单元（否则卷卡丢「候选 N 道」）；
  * 没有选做分区的卷**不该**产生候选单元（这就是性能优化的根据）。

测试库是独立的 `kaoyan_test`（只有种子数据）→ 这里**自建**数据。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.core.paper_choice import paper_units, paper_units_bulk  # noqa: E402
from app.models import (  # noqa: E402
    Module,
    Paper,
    PaperQuestion,
    PaperSection,
    Question,
    Subject,
)

_SUBJECT_CODE = "perftest"


def _make_data() -> tuple[list[int], list[int]]:
    """建两个科目：①普通卷（无选做分区）②候选池卷（choose_count=2）。

    返回 (普通卷 id 列表, 候选池卷 id 列表)。
    """
    with SessionLocal() as s:
        sub = s.scalar(select(Subject).where(Subject.code == _SUBJECT_CODE))
        if sub is None:
            sub = Subject(code=_SUBJECT_CODE, name="性能回归测试")
            s.add(sub)
            s.flush()
        mod = s.scalar(select(Module).where(Module.subject_id == sub.id, Module.code == "m1"))
        if mod is None:
            mod = Module(subject_id=sub.id, code="m1", name="模块一", sort=1)
            s.add(mod)
            s.flush()

        plain: list[int] = []
        pool: list[int] = []
        for i in range(3):
            p = Paper(
                subject_id=sub.id, year=2098, name=f"普通卷{i}",
                total_score=10, duration_minutes=30,
            )
            s.add(p)
            s.flush()
            sec = PaperSection(paper_id=p.id, module_id=mod.id, name="一、选择题", sort=1)
            s.add(sec)
            s.flush()
            for k in range(3):
                q = Question(
                    module_id=mod.id, qtype="single_choice", number=k + 1,
                    stem=f"普通题 {i}-{k}", options=[{"key": c, "text": f"选项{c}"} for c in "ABCD"],
                    answer="A", score=2.0, year=2098,
                )
                s.add(q)
                s.flush()
                s.add(PaperQuestion(section_id=sec.id, question_id=q.id, sort=k))
            plain.append(p.id)

        for i in range(2):
            p = Paper(
                subject_id=sub.id, year=2098, name=f"候选池卷{i}",
                total_score=20, duration_minutes=60,
            )
            s.add(p)
            s.flush()
            sec = PaperSection(
                paper_id=p.id, module_id=mod.id, name="二、案例分析",
                sort=2, choose_count=2, choice_note="选 2 道",
            )
            s.add(sec)
            s.flush()
            for k in range(4):
                q = Question(
                    module_id=mod.id, qtype="essay", number=k + 1,
                    stem=f"案例题 {i}-{k}", answer="答案",
                    score=10.0, year=2098,
                )
                s.add(q)
                s.flush()
                s.add(PaperQuestion(section_id=sec.id, question_id=q.id, sort=k))
            pool.append(p.id)
        s.commit()
        return plain, pool


def test_bulk_matches_per_paper():
    """批量版与逐卷版必须给出**完全一样**的候选单元。"""
    plain, pool = _make_data()
    pids = plain + pool
    with SessionLocal() as s:
        one = {pid: paper_units(s, pid) for pid in pids}
    with SessionLocal() as s:
        bulk = paper_units_bulk(s, pids)
    assert set(one) == set(bulk)
    for pid in pids:
        assert set(one[pid]) == set(bulk[pid]), pid
        for sec in one[pid]:
            a = [(u["key"], u["score"], u["count"]) for u in one[pid][sec]]
            b = [(u["key"], u["score"], u["count"]) for u in bulk[pid][sec]]
            assert a == b, (pid, sec)


def test_bulk_empty_input():
    with SessionLocal() as s:
        assert paper_units_bulk(s, []) == {}


def test_plain_paper_has_units_but_no_choice_section():
    """普通卷没有选做分区 → 卷卡不该显示「候选 N 道」。"""
    plain, _pool = _make_data()
    with SessionLocal() as s:
        for pid in plain:
            units = paper_units_bulk(s, [pid]).get(pid) or {}
            for sec_id in units:
                sec = s.get(PaperSection, sec_id)
                assert sec is not None
                assert not sec.choose_count, "普通卷不该有选做分区"


def test_choice_paper_units_count_matches_candidates():
    """候选池卷：候选单元数 = 候选题数（4 道），choose_count = 2。"""
    _plain, pool = _make_data()
    with SessionLocal() as s:
        for pid in pool:
            units = paper_units_bulk(s, [pid]).get(pid) or {}
            assert units, pid
            for sec_id, us in units.items():
                sec = s.get(PaperSection, sec_id)
                assert sec is not None and sec.choose_count == 2
                assert len(us) == 4, (pid, len(us))
