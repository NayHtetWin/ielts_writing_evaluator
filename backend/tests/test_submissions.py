from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from app.api.routes import submissions as submissions_route
from app.services.model import NormalizedEvaluation, OllamaEvaluationError

_VALID_ESSAY = ("word " * 260).strip()
_VALID_TASK1_RESPONSE = ("word " * 120).strip()
_SHORT_ESSAY = ("word " * 50).strip()


def _fake_evaluation() -> NormalizedEvaluation:
    return NormalizedEvaluation(
        overall_band=6.5,
        task_response=6.0,
        coherence_cohesion=6.5,
        lexical_resource=6.0,
        grammar_range_accuracy=7.0,
        strengths=["Clear position", "Good structure"],
        weaknesses=["Some repetition"],
        improvements=[
            {
                "issue": "Repetitive vocabulary",
                "action": "Use synonyms",
                "example": "Replace 'important' with 'crucial'",
                "explanation": "Improves lexical range.",
            }
        ],
        summary_feedback="Solid Band 6.5 essay with room for lexical variety.",
    )


@pytest.fixture(autouse=True)
def _patch_evaluator(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_evaluate_essay(*_args, **_kwargs):
        return _fake_evaluation()

    monkeypatch.setattr(submissions_route, "evaluate_essay", _fake_evaluate_essay)


async def _get_task2_question_id(client: AsyncClient) -> int:
    response = await client.get("/task2-questions/random")
    assert response.status_code == 200
    return response.json()["id"]


async def _get_task1_question_id(client: AsyncClient) -> int:
    response = await client.get("/task2-questions/random?task_type=task1")
    assert response.status_code == 200
    return response.json()["id"]


async def test_task2_questions_random_requires_auth(async_client: AsyncClient) -> None:
    response = await async_client.get("/task2-questions/random")
    assert response.status_code == 401


async def test_task2_questions_random_returns_seeded_question(auth_client: AsyncClient) -> None:
    response = await auth_client.get("/task2-questions/random")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] > 0
    assert body["question_text"]


async def test_task1_questions_random_returns_seeded_question(auth_client: AsyncClient) -> None:
    response = await auth_client.get("/task2-questions/random?task_type=task1")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] > 0
    assert body["question_text"]
    assert body["task_type"] == "task1"
    assert body["task1_image_url"]


async def test_submit_requires_auth(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/submissions",
        json={"task2_question_id": 1, "essay_text": _VALID_ESSAY},
    )
    assert response.status_code == 401


async def test_submit_rejects_short_essay(auth_client: AsyncClient) -> None:
    question_id = await _get_task2_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": question_id, "essay_text": _SHORT_ESSAY},
    )
    assert response.status_code == 422


async def test_submit_rejects_short_task1_response(auth_client: AsyncClient) -> None:
    question_id = await _get_task1_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"question_id": question_id, "essay_text": _SHORT_ESSAY},
    )
    assert response.status_code == 422


async def test_submit_rejects_unknown_task2_question(auth_client: AsyncClient) -> None:
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": 99999, "essay_text": _VALID_ESSAY},
    )
    assert response.status_code == 404


async def test_submit_happy_path_returns_evaluation(auth_client: AsyncClient) -> None:
    question_id = await _get_task2_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": question_id, "essay_text": _VALID_ESSAY},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["submission"]["status"] == "evaluated"
    assert body["submission"]["word_count"] >= 100
    assert body["evaluation"]["overall_band"] == 6.5
    assert body["evaluation"]["criteria"]["task_response"] == 6.0
    assert len(body["evaluation"]["improvements"]) == 1


async def test_submit_task1_happy_path_returns_evaluation(auth_client: AsyncClient) -> None:
    question_id = await _get_task1_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"question_id": question_id, "essay_text": _VALID_TASK1_RESPONSE},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["submission"]["status"] == "evaluated"
    assert body["submission"]["word_count"] >= 100
    assert body["evaluation"]["overall_band"] == 6.5


async def test_history_returns_only_current_users_records_newest_first(
    auth_client: AsyncClient, async_client: AsyncClient
) -> None:
    question_id = await _get_task2_question_id(auth_client)
    for _ in range(2):
        response = await auth_client.post(
            "/submissions",
            json={"task2_question_id": question_id, "essay_text": _VALID_ESSAY},
        )
        assert response.status_code == 201

    second = await async_client.post(
        "/auth/register",
        json={"email": "other@example.com", "password": "password123"},
    )
    other_headers = {"Authorization": f"Bearer {second.json()['access_token']}"}
    other_response = await async_client.get("/submissions", headers=other_headers)
    assert other_response.status_code == 200
    assert other_response.json() == []

    first_history = await auth_client.get("/submissions")
    assert first_history.status_code == 200
    records = first_history.json()
    assert len(records) == 2
    assert records[0]["overall_band"] == 6.5
    assert records[0]["submitted_at"] >= records[1]["submitted_at"]

    detail_response = await auth_client.get(f"/submissions/{records[0]['id']}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["submission"]["id"] == records[0]["id"]
    assert detail["submission"]["essay_text"]
    assert detail["task2_question"]["question_text"]
    assert detail["evaluation"]["model_name"]

    other_user_detail = await async_client.get(
        f"/submissions/{records[0]['id']}",
        headers=other_headers,
    )
    assert other_user_detail.status_code == 404


async def test_submit_marks_failed_on_evaluator_error(
    auth_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _boom(*_args, **_kwargs):
        raise OllamaEvaluationError(
            'Ollama API error 503: {"error": {"code": 503, "status": "UNAVAILABLE"}}'
        )

    monkeypatch.setattr(submissions_route, "evaluate_essay", _boom)

    question_id = await _get_task2_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": question_id, "essay_text": _VALID_ESSAY},
    )
    assert response.status_code == 502

    detail = response.json()["detail"]
    assert detail == submissions_route.EVALUATION_UNAVAILABLE_DETAIL
    assert "Ollama" not in detail
    assert "503" not in detail
    assert "UNAVAILABLE" not in detail

    history = await auth_client.get("/submissions")
    assert history.status_code == 200
    records = history.json()
    assert records == []


async def test_submit_without_writing_started_at_leaves_duration_null(
    auth_client: AsyncClient,
) -> None:
    question_id = await _get_task2_question_id(auth_client)
    response = await auth_client.post(
        "/submissions",
        json={"task2_question_id": question_id, "essay_text": _VALID_ESSAY},
    )
    assert response.status_code == 201, response.text

    history = await auth_client.get("/submissions")
    rows = history.json()
    assert rows
    assert rows[0]["task_type"] == "task2"
    assert rows[0]["writing_duration_seconds"] is None

    detail = await auth_client.get(f"/submissions/{rows[0]['id']}")
    body = detail.json()
    assert body["submission"]["writing_duration_seconds"] is None
    assert body["submission"]["writing_started_at"] is None
    assert body["task2_question"]["task_type"] == "task2"


async def test_submit_with_writing_started_at_persists_duration(
    auth_client: AsyncClient,
) -> None:
    question_id = await _get_task2_question_id(auth_client)
    started_at = datetime.now(timezone.utc) - timedelta(minutes=15)
    response = await auth_client.post(
        "/submissions",
        json={
            "task2_question_id": question_id,
            "essay_text": _VALID_ESSAY,
            "writing_started_at": started_at.isoformat(),
        },
    )
    assert response.status_code == 201, response.text

    history = await auth_client.get("/submissions")
    rows = history.json()
    assert rows
    duration = rows[0]["writing_duration_seconds"]
    assert duration is not None
    assert duration >= 15 * 60 - 5
    assert duration <= 15 * 60 + 60


async def test_submit_rejects_future_writing_started_at(
    auth_client: AsyncClient,
) -> None:
    question_id = await _get_task2_question_id(auth_client)
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    response = await auth_client.post(
        "/submissions",
        json={
            "task2_question_id": question_id,
            "essay_text": _VALID_ESSAY,
            "writing_started_at": future.isoformat(),
        },
    )
    assert response.status_code == 422
