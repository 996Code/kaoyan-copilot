"""备考目标：每个科目一条（目标分 + 目标院校/岗位 + AI 可达性分析）。

为什么要有这张表：
  - 「过线概率」用的是考试域写死的默认目标分（管综 120 / 英二 55 …），
    但每个人的目标不一样（有人冲 150 分，有人保 60 分及格）。
  - 目标院校 / 目标岗位（公考）这类信息只能由用户自己填，域配置里放不下。
  - 分析结果（能不能达到、靠哪些考点提分）随学习状态变化，缓存在同一行上，
    用户点「重新分析」才刷新，避免每次进首页都调 LLM。

一个用户 + 一个科目 = 一条（track 也存一份，便于跨域切换时区分同名科目）。
"""

from typing import Optional

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class StudyGoal(Base, TimestampMixin):
    """一个科目的备考目标与 AI 分析结果。"""

    __tablename__ = "study_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    track: Mapped[str] = mapped_column(String(16), default="kaoyan")
    subject_code: Mapped[str] = mapped_column(String(32))
    # 目标分（该科满分由域配置给出，目标不能超过满分）
    target_score: Mapped[float] = mapped_column(Numeric(5, 1))
    # 目标院校 / 目标岗位 / 其他自由备注（如「目标院校：某某大学 会计专硕」）
    target_label: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    # AI 分析结果（JSON）：可达性判定、提分优先级、行动建议
    analysis: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    analysis_at: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    user: Mapped["User"] = relationship()  # noqa: F821

    __table_args__ = (UniqueConstraint("user_id", "track", "subject_code"),)
