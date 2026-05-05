from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exception_handlers import http_exception_handler as default_http_exception_handler
from fastapi.responses import JSONResponse

from app.api.middleware import REQUEST_ID_HEADER
from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str | None:
    try:
        value = getattr(request.state, "request_id", None)
    except Exception:
        value = None
    return value if isinstance(value, str) and value else None


def _request_context(request: Request) -> dict[str, object]:
    user_id: object = None
    try:
        user = getattr(request.state, "user", None)
        if user is not None:
            user_id = getattr(user, "id", None)
    except Exception:
        user_id = None
    return {
        "method": request.method,
        "path": request.url.path,
        "user_id": user_id,
    }


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    token = request_id_var.set(request_id) if request_id else None
    try:
        logger.exception(
            "Unhandled exception",
            extra=_request_context(request),
        )
    finally:
        if token is not None:
            request_id_var.reset(token)

    response = JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )
    if request_id:
        response.headers[REQUEST_ID_HEADER] = request_id
    return response


async def logged_http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code >= 500:
        logger.error(
            "HTTPException %s: %s",
            exc.status_code,
            exc.detail,
            extra={**_request_context(request), "status_code": exc.status_code},
        )
    return await default_http_exception_handler(request, exc)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, logged_http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
