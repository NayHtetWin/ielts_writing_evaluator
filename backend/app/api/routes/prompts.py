import random

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.models.writing_question import WritingQuestion
from app.schemas.prompt import Task2QuestionRead

router = APIRouter(prefix="/task2-questions", tags=["task2-questions"])


@router.get("/random", response_model=Task2QuestionRead)
async def get_random_task2_question(
    session: DbSession,
    _current_user: CurrentUser,
    task_type: str = Query(default="task2", min_length=1, max_length=32),
) -> Task2QuestionRead:
    result = await session.execute(
        select(WritingQuestion).where(
            WritingQuestion.task_type == task_type,
            WritingQuestion.is_active.is_(True),
        )
    )
    task2_questions = list(result.scalars().all())
    if not task2_questions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active writing questions available for task_type '{task_type}'.",
        )
    chosen = random.choice(task2_questions)
    return Task2QuestionRead.model_validate(chosen)
