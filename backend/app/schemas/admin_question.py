from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AdminQuestionTask2Create(BaseModel):
    task_type: Literal["task2"] = "task2"
    question: str = Field(min_length=1)
    is_active: bool = True


class AdminQuestionPatch(BaseModel):
    """JSON PATCH: learner-facing question text, active flag, Task 1 AI-only context (object/array or null to clear)."""

    question: str | None = Field(default=None, min_length=1)
    is_active: bool | None = None
    task1_ai_context: Any | None = None

    @field_validator("task1_ai_context")
    @classmethod
    def _task1_ai_context_structure(cls, v: Any) -> Any:
        if v is None:
            return v
        if not isinstance(v, (dict, list)):
            raise ValueError("task1_ai_context must be a JSON object or array.")
        return v


class AdminQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_type: str
    question: str
    is_active: bool
    created_at: datetime
    task1_image_url: str | None = None
    task1_visual_type: str | None = None
    task1_ai_context: dict[str, Any] | list[Any] | None = None


class AdminQuestionListResponse(BaseModel):
    items: list[AdminQuestionRead]
    total: int


class AdminGenerateContextResponse(BaseModel):
    task1_ai_context: dict[str, Any]
