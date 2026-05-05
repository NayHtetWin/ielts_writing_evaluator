from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from fastapi import APIRouter, HTTPException, Query, Request, status
from starlette.datastructures import UploadFile
from starlette.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentAdminUser, DbSession
from app.core.config import get_settings
from app.models.submission import EssaySubmission
from app.models.writing_question import WritingQuestion
from app.schemas.admin_question import (
    AdminGenerateContextResponse,
    AdminQuestionListResponse,
    AdminQuestionPatch,
    AdminQuestionRead,
    AdminQuestionTask2Create,
)
from app.services.model import OllamaVisionError, generate_task1_context_from_image
from app.services.task1_upload import read_upload_with_limit, save_task1_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])


def _parse_task1_ai_context_from_form(raw: object | None) -> dict[str, Any] | list[Any] | None:
    """Optional multipart field: JSON string; empty or missing → None."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="task1_ai_context must be a string containing JSON.",
        )
    text = raw.strip()
    if not text:
        return None
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"task1_ai_context is not valid JSON: {exc}",
        ) from exc
    if not isinstance(value, (dict, list)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="task1_ai_context JSON must be an object or array.",
        )
    return value


def _parse_form_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    return str(raw).lower() in ("1", "true", "yes", "on")


async def _count_submissions(session: AsyncSession, prompt_id: int) -> int:
    stmt = select(func.count()).select_from(EssaySubmission).where(EssaySubmission.prompt_id == prompt_id)
    result = await session.execute(stmt)
    return int(result.scalar_one() or 0)


@router.get("/questions", response_model=AdminQuestionListResponse)
async def list_questions(
    session: DbSession,
    _admin: CurrentAdminUser,
    task_type: str | None = Query(None, description="task1 or task2"),
    is_active: bool | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> AdminQuestionListResponse:
    conds: list = []
    if task_type is not None:
        conds.append(WritingQuestion.task_type == task_type)
    if is_active is not None:
        conds.append(WritingQuestion.is_active == is_active)

    count_stmt = select(func.count()).select_from(WritingQuestion)
    list_stmt = select(WritingQuestion).order_by(WritingQuestion.created_at.desc())
    if conds:
        count_stmt = count_stmt.where(*conds)
        list_stmt = list_stmt.where(*conds)

    total_result = await session.execute(count_stmt)
    total = int(total_result.scalar_one() or 0)

    list_stmt = list_stmt.offset(skip).limit(limit)
    rows_result = await session.execute(list_stmt)
    rows = rows_result.scalars().all()
    items = [AdminQuestionRead.model_validate(r) for r in rows]
    return AdminQuestionListResponse(items=items, total=total)


@router.post("/questions", response_model=AdminQuestionRead, status_code=status.HTTP_201_CREATED)
async def create_question(
    request: Request,
    session: DbSession,
    _admin: CurrentAdminUser,
) -> AdminQuestionRead:
    settings = get_settings()
    content_type = request.headers.get("content-type", "").lower()

    if "application/json" in content_type:
        body = await request.json()
        payload = AdminQuestionTask2Create.model_validate(body)
        row = WritingQuestion(
            task_type="task2",
            question=payload.question.strip(),
            is_active=payload.is_active,
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return AdminQuestionRead.model_validate(row)

    if "multipart/form-data" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Expected application/json (Task 2) or multipart/form-data (Task 1).",
        )

    form = await request.form()
    raw_task = form.get("task_type")
    if raw_task != "task1":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="multipart create requires task_type=task1.",
        )

    desc = form.get("description")
    if not isinstance(desc, str) or not desc.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="description is required for Task 1.",
        )

    image_field = form.get("image")
    if not isinstance(image_field, UploadFile):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image file is required for Task 1.",
        )

    data, mime = await read_upload_with_limit(image_field, settings.max_upload_bytes)
    public_url = save_task1_file(data, mime, settings.upload_dir_path)
    is_active = _parse_form_bool(form.get("is_active"), default=True)
    ai_ctx = _parse_task1_ai_context_from_form(form.get("task1_ai_context"))

    row = WritingQuestion(
        task_type="task1",
        question=desc.strip(),
        is_active=is_active,
        task1_image_url=public_url,
        task1_visual_type=None,
        task1_ai_context=ai_ctx,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return AdminQuestionRead.model_validate(row)


@router.get("/questions/{question_id}", response_model=AdminQuestionRead)
async def get_question(
    question_id: int,
    session: DbSession,
    _admin: CurrentAdminUser,
) -> AdminQuestionRead:
    result = await session.execute(select(WritingQuestion).where(WritingQuestion.id == question_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    return AdminQuestionRead.model_validate(row)


@router.post(
    "/questions/generate-context",
    response_model=AdminGenerateContextResponse,
)
async def generate_context(
    request: Request,
    session: DbSession,
    _admin: CurrentAdminUser,
) -> AdminGenerateContextResponse:
    del session
    content_type = request.headers.get("content-type", "").lower()
    if "multipart/form-data" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Expected multipart/form-data.",
        )
    form = await request.form()
    image_field = form.get("image")
    if not isinstance(image_field, UploadFile):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image file is required.",
        )
    description = form.get("description")
    if description is not None and not isinstance(description, str):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="description must be a string.",
        )
    settings = get_settings()
    data, mime = await read_upload_with_limit(image_field, settings.max_upload_bytes)
    try:
        generated = await generate_task1_context_from_image(
            data,
            mime_type=mime,
            description=description.strip() if isinstance(description, str) else None,
        )
    except OllamaVisionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Context generation failed: {exc}",
        ) from exc
    return AdminGenerateContextResponse(task1_ai_context=generated)


@router.patch("/questions/{question_id}", response_model=AdminQuestionRead)
async def patch_question(
    question_id: int,
    request: Request,
    session: DbSession,
    _admin: CurrentAdminUser,
) -> AdminQuestionRead:
    settings = get_settings()
    result = await session.execute(select(WritingQuestion).where(WritingQuestion.id == question_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    content_type = request.headers.get("content-type", "").lower()

    if "multipart/form-data" in content_type:
        form = await request.form()
        desc = form.get("description")
        if isinstance(desc, str) and desc.strip():
            row.question = desc.strip()
        if form.get("is_active") is not None:
            row.is_active = _parse_form_bool(form.get("is_active"), default=row.is_active)
        image_field = form.get("image")
        if isinstance(image_field, UploadFile) and image_field.filename:
            if row.task_type != "task1":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Image upload applies to Task 1 questions only.",
                )
            data, mime = await read_upload_with_limit(image_field, settings.max_upload_bytes)
            old_url = row.task1_image_url
            public_url = save_task1_file(data, mime, settings.upload_dir_path)
            row.task1_image_url = public_url
            _try_remove_uploaded_file(old_url, settings.upload_dir_path)
        if form.get("task1_ai_context") is not None:
            if row.task_type != "task1":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="task1_ai_context applies to Task 1 questions only.",
                )
            row.task1_ai_context = _parse_task1_ai_context_from_form(form.get("task1_ai_context"))
        await session.commit()
        await session.refresh(row)
        return AdminQuestionRead.model_validate(row)

    if "application/json" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Expected application/json or multipart/form-data.",
        )

    body = await request.json()
    patch = AdminQuestionPatch.model_validate(body)
    updates = patch.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields to update.",
        )
    if "task1_ai_context" in updates and row.task_type != "task1":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="task1_ai_context applies to Task 1 questions only.",
        )
    if "question" in updates and updates["question"] is not None:
        row.question = updates["question"].strip()
    if "is_active" in updates:
        row.is_active = updates["is_active"]
    if "task1_ai_context" in updates:
        row.task1_ai_context = updates["task1_ai_context"]
    await session.commit()
    await session.refresh(row)
    return AdminQuestionRead.model_validate(row)


def _try_remove_uploaded_file(public_url: str | None, upload_root: Path) -> None:
    if not public_url or not public_url.startswith("/static/task1/"):
        return
    name = public_url.removeprefix("/static/task1/").lstrip("/")
    if not name or "/" in name:
        return
    path = upload_root / name
    try:
        if path.is_file():
            path.unlink()
    except OSError as exc:
        logger.warning("Could not remove old image %s: %s", path, exc)


@router.delete(
    "/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_question(
    question_id: int,
    session: DbSession,
    _admin: CurrentAdminUser,
) -> Response:
    settings = get_settings()
    result = await session.execute(select(WritingQuestion).where(WritingQuestion.id == question_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

    n = await _count_submissions(session, question_id)
    if n > 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot delete: {n} submission(s) reference this question.",
        )

    img = row.task1_image_url
    await session.delete(row)
    await session.commit()
    _try_remove_uploaded_file(img, settings.upload_dir_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
