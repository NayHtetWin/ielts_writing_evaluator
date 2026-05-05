from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import cast

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.models.writing_question import WritingQuestion
from app.models.submission import EssayEvaluation, EssaySubmission, SubmissionStatus
from app.schemas.submission import (
    CriteriaBands,
    EvaluationRead,
    EvaluationDetailRead,
    HistoryItem,
    ImprovementItem,
    SubmissionCreate,
    SubmissionCreateResponse,
    SubmissionDetailQuestion,
    SubmissionDetailResponse,
    SubmissionDetailSubmission,
    SubmissionSummary,
)
from app.services.model import (
    NormalizedEvaluation,
    OllamaEvaluationError,
    evaluate_essay,
)

router = APIRouter(prefix="/submissions", tags=["submissions"])
logger = logging.getLogger(__name__)

MIN_WORDS_TASK1 = 100
MIN_WORDS_TASK2 = 100
_WORD_RE = re.compile(r"\S+")
_MAX_DURATION_SECONDS = 86_400
_FUTURE_SKEW_TOLERANCE = timedelta(minutes=5)

EVALUATION_UNAVAILABLE_DETAIL = (
    "Evaluation service is temporarily unavailable. Please try again later."
)


def _count_words(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _compute_duration_seconds(
    writing_started_at: datetime, submitted_at: datetime
) -> int:
    delta = _as_utc(submitted_at) - _as_utc(writing_started_at)
    seconds = int(delta.total_seconds())
    if seconds < 0:
        return 0
    if seconds > _MAX_DURATION_SECONDS:
        return _MAX_DURATION_SECONDS
    return seconds


def _to_evaluation_read(normalized: NormalizedEvaluation) -> EvaluationRead:
    return EvaluationRead(
        overall_band=normalized.overall_band,
        criteria=CriteriaBands(
            task_response=normalized.task_response,
            coherence_cohesion=normalized.coherence_cohesion,
            lexical_resource=normalized.lexical_resource,
            grammar_range_accuracy=normalized.grammar_range_accuracy,
        ),
        strengths=normalized.strengths,
        weaknesses=normalized.weaknesses,
        improvements=[ImprovementItem(**item) for item in normalized.improvements],
        summary_feedback=normalized.summary_feedback,
    )


@router.post(
    "",
    response_model=SubmissionCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_submission(
    payload: SubmissionCreate,
    session: DbSession,
    current_user: CurrentUser,
) -> SubmissionCreateResponse:
    essay_text = payload.essay_text.strip()
    word_count = _count_words(essay_text)

    writing_question = await session.get(WritingQuestion, payload.question_id)
    if writing_question is None or not writing_question.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Writing question not found.",
        )

    min_words = (
        MIN_WORDS_TASK1
        if writing_question.task_type == "task1"
        else MIN_WORDS_TASK2
    )
    if word_count < min_words:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Response must be at least {min_words} words for this task (got {word_count}).",
        )

    writing_started_at = payload.writing_started_at
    if writing_started_at is not None:
        started_utc = _as_utc(writing_started_at)
        if started_utc > datetime.now(timezone.utc) + _FUTURE_SKEW_TOLERANCE:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="writing_started_at is in the future beyond allowed skew.",
            )
        writing_started_at = started_utc

    submission = EssaySubmission(
        user_id=current_user.id,
        prompt_id=writing_question.id,
        essay_text=essay_text,
        word_count=word_count,
        status=SubmissionStatus.PENDING.value,
        writing_started_at=writing_started_at,
    )
    session.add(submission)
    await session.commit()
    await session.refresh(submission)

    if writing_started_at is not None:
        submission.writing_duration_seconds = _compute_duration_seconds(
            writing_started_at, submission.submitted_at
        )

    try:
        if writing_question.task_type == "task1":
            ctx = writing_question.task1_ai_context
            stimulus = json.dumps(ctx, ensure_ascii=True) if ctx is not None else None
            normalized = await evaluate_essay(
                writing_question.question,
                essay_text,
                word_count,
                task_type="task1",
                task1_stimulus_context=stimulus,
            )
        else:
            normalized = await evaluate_essay(
                writing_question.question,
                essay_text,
                word_count,
                task_type="task2",
            )
    except OllamaEvaluationError as exc:
        logger.exception(
            "Ollama evaluation rejected submission",
            extra={"user_id": current_user.id, "submission_id": submission.id},
        )
        submission.status = SubmissionStatus.FAILED.value
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=EVALUATION_UNAVAILABLE_DETAIL,
        ) from exc

    evaluation = EssayEvaluation(
        submission_id=submission.id,
        overall_band=normalized.overall_band,
        task_response_band=normalized.task_response,
        coherence_cohesion_band=normalized.coherence_cohesion,
        lexical_resource_band=normalized.lexical_resource,
        grammar_range_accuracy_band=normalized.grammar_range_accuracy,
        strengths=normalized.strengths,
        weaknesses=normalized.weaknesses,
        improvements=normalized.improvements,
        summary_feedback=normalized.summary_feedback,
        model_name=normalized.model_name,
    )
    session.add(evaluation)
    submission.status = SubmissionStatus.EVALUATED.value
    try:
        await session.commit()
        await session.refresh(submission)
    except SQLAlchemyError:
        logger.exception(
            "Failed to persist evaluation",
            extra={"user_id": current_user.id, "submission_id": submission.id},
        )
        raise

    return SubmissionCreateResponse(
        submission=SubmissionSummary.model_validate(submission),
        evaluation=_to_evaluation_read(normalized),
    )


@router.get("", response_model=list[HistoryItem])
async def list_submissions(
    session: DbSession,
    current_user: CurrentUser,
) -> list[HistoryItem]:
    stmt = (
        select(EssaySubmission)
        .options(
            selectinload(EssaySubmission.prompt),
            selectinload(EssaySubmission.evaluation),
        )
        .where(EssaySubmission.user_id == current_user.id)
        .where(EssaySubmission.status != SubmissionStatus.FAILED.value)
        .order_by(EssaySubmission.submitted_at.desc())
        .limit(20)
    )
    result = await session.execute(stmt)
    rows = result.scalars().all()

    items: list[HistoryItem] = []
    for row in rows:
        overall = (
            float(cast(float, row.evaluation.overall_band))
            if row.evaluation is not None
            else None
        )
        items.append(
            HistoryItem(
                id=row.id,
                submitted_at=row.submitted_at,
                word_count=row.word_count,
                question_text=row.prompt.question if row.prompt else "Question unavailable",
                overall_band=overall,
                task_type=row.prompt.task_type if row.prompt else "task2",
                writing_duration_seconds=row.writing_duration_seconds,
                status=row.status,
            )
        )
    return items


@router.get("/{submission_id}", response_model=SubmissionDetailResponse)
async def get_submission_detail(
    submission_id: int,
    session: DbSession,
    current_user: CurrentUser,
) -> SubmissionDetailResponse:
    stmt = (
        select(EssaySubmission)
        .options(
            selectinload(EssaySubmission.prompt),
            selectinload(EssaySubmission.evaluation),
        )
        .where(EssaySubmission.id == submission_id)
        .where(EssaySubmission.user_id == current_user.id)
        .where(EssaySubmission.status != SubmissionStatus.FAILED.value)
    )
    result = await session.execute(stmt)
    row = result.scalar_one_or_none()
    if row is None or row.evaluation is None or row.prompt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")

    return SubmissionDetailResponse(
        submission=SubmissionDetailSubmission(
            id=row.id,
            submitted_at=row.submitted_at,
            word_count=row.word_count,
            status=row.status,
            essay_text=row.essay_text,
            writing_started_at=row.writing_started_at,
            writing_duration_seconds=row.writing_duration_seconds,
        ),
        task2_question=SubmissionDetailQuestion(
            id=row.prompt.id,
            question_text=row.prompt.question,
            task_type=row.prompt.task_type,
            task1_image_url=row.prompt.task1_image_url,
        ),
        evaluation=EvaluationDetailRead(
            overall_band=float(cast(float, row.evaluation.overall_band)),
            criteria=CriteriaBands(
                task_response=float(cast(float, row.evaluation.task_response_band)),
                coherence_cohesion=float(cast(float, row.evaluation.coherence_cohesion_band)),
                lexical_resource=float(cast(float, row.evaluation.lexical_resource_band)),
                grammar_range_accuracy=float(cast(float, row.evaluation.grammar_range_accuracy_band)),
            ),
            strengths=row.evaluation.strengths or [],
            weaknesses=row.evaluation.weaknesses or [],
            improvements=[ImprovementItem(**item) for item in (row.evaluation.improvements or [])],
            summary_feedback=row.evaluation.summary_feedback,
            model_name=row.evaluation.model_name,
        ),
    )
