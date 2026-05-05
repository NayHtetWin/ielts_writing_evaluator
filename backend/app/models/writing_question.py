from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class WritingQuestion(Base):
    __tablename__ = "writing_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, default="task2", index=True)
    question: Mapped[str] = mapped_column(String, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    task1_visual_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    task1_image_url: Mapped[str | None] = mapped_column(String, nullable=True)
    task1_rubric_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    #: Structured stimulus for future Task 1 AI evaluation; not exposed on learner APIs.
    task1_ai_context: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSON, nullable=True)
