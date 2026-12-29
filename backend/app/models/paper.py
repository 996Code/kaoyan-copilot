from typing import Optional

from sqlalchemy import ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Paper(Base, TimestampMixin):
    """整卷：一套真题/模拟卷（模考的载体）。"""

    __tablename__ = "papers"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    year: Mapped[int] = mapped_column()
    name: Mapped[str] = mapped_column(String(128))
    total_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 1), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(default=180)
    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # real/mock

    subject: Mapped["Subject"] = relationship()
    sections: Mapped[list["PaperSection"]] = relationship(
        back_populates="paper", order_by="PaperSection.sort"
    )


class PaperSection(Base, TimestampMixin):
    """卷内分区：管综(数学/逻辑/写作)、英语二(完形/阅读/翻译/写作)。"""

    __tablename__ = "paper_sections"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"))
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id"))
    name: Mapped[str] = mapped_column(String(64))
    sort: Mapped[int] = mapped_column(default=0)
    score_subtotal: Mapped[Optional[float]] = mapped_column(Numeric(5, 1), nullable=True)
    suggested_minutes: Mapped[Optional[int]] = mapped_column(nullable=True)
    # 原卷分区答题说明
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # 选做语义：该分区是「候选题池里选 N 个」→ 选 N 个单元作答（高项案例 3 选 2 / 论文 N 选 1）。
    # NULL = 全部必答（普通卷，不受影响）。
    choose_count: Mapped[Optional[int]] = mapped_column(nullable=True)
    # 选做说明（展示在答题页顶部，如「本卷从 3 个案例中选 2 个作答」）
    choice_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    paper: Mapped["Paper"] = relationship(back_populates="sections")
    items: Mapped[list["PaperQuestion"]] = relationship(
        back_populates="section", order_by="PaperQuestion.sort"
    )


class PaperQuestion(Base, TimestampMixin):
    """分区内的题目排列（含题组在卷内的顺序）。"""

    __tablename__ = "paper_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("paper_sections.id"))
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    group_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("question_groups.id"), nullable=True
    )  # 题组整体入卷时记录，前端按组渲染
    sort: Mapped[int] = mapped_column(default=0)

    section: Mapped["PaperSection"] = relationship(back_populates="items")
    question: Mapped["Question"] = relationship()

    __table_args__ = (UniqueConstraint("section_id", "question_id"),)


class PaperGenJob(Base, TimestampMixin):
    """AI 出卷任务：后台生成整卷/专项卷，前端轮询进度。"""

    __tablename__ = "paper_gen_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    subject_code: Mapped[str] = mapped_column(String(16))  # gz199 / en2
    # mode(full/partial)、difficulty(basic/standard/advanced)、modules(专项卷模块码列表)
    params: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued/generating/done/failed
    progress: Mapped[int] = mapped_column(default=0)  # 0-100
    stage: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)  # 展示用阶段文案
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    paper_id: Mapped[Optional[int]] = mapped_column(ForeignKey("papers.id"), nullable=True)
    question_count: Mapped[Optional[int]] = mapped_column(nullable=True)

    paper: Mapped[Optional["Paper"]] = relationship()
