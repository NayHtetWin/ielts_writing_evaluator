from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.writing_question import WritingQuestion


class SubmissionStatus(StrEnum):
    PENDING = "pending_evaluation"
    EVALUATED = "evaluated"
    FAILED = "failed"


class EssaySubmission(Base):
    __tablename__ = "essay_submissions"
    __table_args__ = (
        CheckConstraint("word_count >= 1", name="essay_submissions_wordcount_ck"),
        CheckConstraint(
            "status in ('pending_evaluation','evaluated','failed')",
            name="essay_submissions_status_ck",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("writing_questions.id"), nullable=False, index=True
    )
    essay_text: Mapped[str] = mapped_column(String, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    writing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    writing_duration_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    prompt: Mapped[WritingQuestion] = relationship(WritingQuestion, lazy="joined")
    evaluation: Mapped[EssayEvaluation | None] = relationship(
        "EssayEvaluation",
        back_populates="submission",
        uselist=False,
        lazy="joined",
    )


class EssayEvaluation(Base):
    __tablename__ = "essay_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("essay_submissions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    overall_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    task_response_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    coherence_cohesion_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    lexical_resource_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    grammar_range_accuracy_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    strengths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    weaknesses: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    improvements: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    summary_feedback: Mapped[str] = mapped_column(String, nullable=False, default="")
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="gemini-2.5-flash")
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    submission: Mapped[EssaySubmission] = relationship(
        EssaySubmission, back_populates="evaluation"
    )
