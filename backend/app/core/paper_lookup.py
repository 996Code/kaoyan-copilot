"""按「科目 + 卷名」查卷的唯一入口 —— 跨域隔离的硬保证。

**为什么不能只按卷名查**
------------------------
软考五个资格（高项 / 系统分析师 / 系统架构设计师 / 网络规划设计师 /
系统规划与管理师）的卷名形态**完全一样**：

    「2020年下半年 综合知识」「2021年上半年 案例分析」「2022年上半年 论文」

而且期次名也大面积重合 —— `2020年下半年` 五个科目都有真题卷。若只按
`Paper.name == ...` 查卷：

  * 查「2020年下半年 综合知识」会命中**别的科目**的同名卷 → 题挂到别的科目的
    卷上，卷卡上出现别的科目的题；
  * `--reset`（按 `source='ruankao'` 全删）会把新科目的卷整批删光。

**规矩**：软考域的一切卷查询必须带 `subject_id` 过滤。历史脚本
（`import_awesome_md.py` / `import_cnitpm_docx.py` / `import_emacle_docx.py` /
`import_itpm_ocr.py` / `import_gaoxiang.py`）曾只按卷名查，已全部改走本模块。

**为什么不是「再加个前缀」**
--------------------------
改卷名（如加科目前缀）会让「真题卷名 = 期次 + 块」这条全站口径失效
（`paper_choice` / 报告页 / 卷卡都按卷名解析块名），且历史卷要重命名。
加 `subject_id` 过滤是**零迁移**的做法：老数据不用动，查询变精确。
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Paper

# 软考域的卷 source 标记
RUANKAO_SOURCE = "ruankao"


def find_paper(
    session: Session,
    subject_id: int,
    name: str,
    source: Optional[str] = RUANKAO_SOURCE,
) -> Optional[Paper]:
    """按「科目 + 卷名」查卷（可选再按 source 收窄）。

    `source=None` 表示不限来源（AI 卷也查）。
    """
    stmt = select(Paper).where(Paper.subject_id == subject_id, Paper.name == name)
    if source is not None:
        stmt = stmt.where(Paper.source == source)
    return session.scalar(stmt)


def find_papers(session: Session, subject_id: int, source: Optional[str] = RUANKAO_SOURCE) -> list[Paper]:
    """某科目下的全部卷（按 id 升序）。"""
    stmt = select(Paper).where(Paper.subject_id == subject_id)
    if source is not None:
        stmt = stmt.where(Paper.source == source)
    return list(session.scalars(stmt.order_by(Paper.id)).all())


def paper_ids(session: Session, subject_id: int, source: Optional[str] = RUANKAO_SOURCE) -> list[int]:
    """某科目下的卷 id 列表（`--reset` 之类要按科目清卷时用）。"""
    stmt = select(Paper.id).where(Paper.subject_id == subject_id)
    if source is not None:
        stmt = stmt.where(Paper.source == source)
    return list(session.scalars(stmt).all())
