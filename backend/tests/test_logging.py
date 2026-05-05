from __future__ import annotations

import logging
import re

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.routes import submissions as submissions_route
from app.main import app
from app.services.model import OllamaEvaluationError

_BOOM_PATH = "/__test/boom"


def _ensure_boom_route() -> None:
    for route in app.router.routes:
        if getattr(route, "path", None) == _BOOM_PATH:
            return

    async def _boom() -> dict[str, str]:
        raise RuntimeError("boom")

    app.add_api_route(_BOOM_PATH, _boom, methods=["GET"])


async def test_unhandled_exception_logs_error(
    async_client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    _ensure_boom_route()
    caplog.set_level(logging.ERROR)

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(_BOOM_PATH)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}

    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert error_records, "expected at least one ERROR record for the unhandled exception"
    unhandled = [r for r in error_records if r.getMessage() == "Unhandled exception"]
    assert unhandled, f"expected 'Unhandled exception' log, got: {[r.getMessage() for r in error_records]}"

    record = unhandled[0]
    assert record.exc_info is not None
    assert record.exc_info[0] is RuntimeError
    assert getattr(record, "path", None) == _BOOM_PATH
    assert getattr(record, "method", None) == "GET"

    assert response.headers.get("X-Request-ID")


async def test_4xx_not_logged_as_error(
    async_client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR)

    response = await async_client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "password123"},
    )
    assert response.status_code == 401

    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert error_records == [], (
        "4xx responses must not emit ERROR logs, got: "
        f"{[(r.name, r.getMessage()) for r in error_records]}"
    )


async def test_ollama_failure_logs_exception(
    auth_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def _boom(*_args, **_kwargs):
        raise OllamaEvaluationError("simulated")

    monkeypatch.setattr(submissions_route, "evaluate_essay", _boom)
    caplog.set_level(logging.ERROR)

    question_response = await auth_client.get("/task2-questions/random")
    assert question_response.status_code == 200
    question_id = question_response.json()["id"]

    essay = ("word " * 260).strip()
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": question_id, "essay_text": essay},
    )
    assert response.status_code == 502

    matches = [
        r
        for r in caplog.records
        if r.levelno == logging.ERROR
        and r.getMessage() == "Ollama evaluation rejected submission"
    ]
    assert matches, "expected a 'Ollama evaluation rejected submission' ERROR log"
    record = matches[0]
    assert getattr(record, "user_id", None) is not None
    assert getattr(record, "submission_id", None) is not None
    assert record.exc_info is not None
    assert record.exc_info[0] is OllamaEvaluationError


async def test_request_id_round_trip(async_client: AsyncClient) -> None:
    custom = "abc123"
    response_with = await async_client.get("/health", headers={"X-Request-ID": custom})
    assert response_with.status_code == 200
    assert response_with.headers.get("X-Request-ID") == custom

    response_without = await async_client.get("/health")
    assert response_without.status_code == 200
    generated = response_without.headers.get("X-Request-ID")
    assert generated is not None
    assert re.fullmatch(r"[0-9a-f]{32}", generated), generated
