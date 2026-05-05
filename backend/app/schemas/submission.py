from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class SubmissionCreate(BaseModel):
    question_id: int = Field(
        gt=0,
        validation_alias=AliasChoices("question_id", "task2_question_id", "prompt_id"),
    )
    essay_text: str = Field(min_length=1)
    writing_started_at: datetime | None = None


class ImprovementItem(BaseModel):
    issue: str
    action: str
    example: str
    explanation: str


class CriteriaBands(BaseModel):
    task_response: float
    coherence_cohesion: float
    lexical_resource: float
    grammar_range_accuracy: float


class EvaluationRead(BaseModel):
    overall_band: float
    criteria: CriteriaBands
    strengths: list[str]
    weaknesses: list[str]
    improvements: list[ImprovementItem]
    summary_feedback: str


class EvaluationDetailRead(EvaluationRead):
    model_name: str


class SubmissionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    submitted_at: datetime
    word_count: int
    status: str


class SubmissionCreateResponse(BaseModel):
    submission: SubmissionSummary
    evaluation: EvaluationRead


class HistoryItem(BaseModel):
    id: int
    submitted_at: datetime
    word_count: int
    question_text: str
    overall_band: float | None
    task_type: str
    writing_duration_seconds: int | None = None
    status: str


class SubmissionDetailSubmission(BaseModel):
    id: int
    submitted_at: datetime
    word_count: int
    status: str
    essay_text: str
    writing_started_at: datetime | None = None
    writing_duration_seconds: int | None = None


class SubmissionDetailQuestion(BaseModel):
    id: int
    question_text: str
    task_type: str
    task1_image_url: str | None = None


class SubmissionDetailResponse(BaseModel):
    submission: SubmissionDetailSubmission
    task2_question: SubmissionDetailQuestion
    evaluation: EvaluationDetailRead
