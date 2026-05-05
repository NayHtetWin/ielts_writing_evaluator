import io
import json

import pytest
from httpx import ASGITransport, AsyncClient

from app.api import deps as deps_module
from app.core import db as db_module
from app.main import app
from app.models import Base
from app.models.submission import EssaySubmission
from app.services.seed import seed_initial_writing_questions
from app.models.user import User


@pytest.mark.asyncio
async def test_learner_forbidden_on_admin_list(auth_client) -> None:
    response = await auth_client.get("/admin/questions")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_list_and_create_task2(admin_client) -> None:
    list_r = await admin_client.get("/admin/questions")
    assert list_r.status_code == 200
    assert "items" in list_r.json() and "total" in list_r.json()

    create_r = await admin_client.post(
        "/admin/questions",
        json={"task_type": "task2", "question": "Admin-created Task 2 prompt for testing.", "is_active": True},
    )
    assert create_r.status_code == 201, create_r.text
    body = create_r.json()
    assert body["task_type"] == "task2"
    assert body["is_active"] is True
    assert "Admin-created" in body["question"]

    by_id = await admin_client.get(f"/admin/questions/{body['id']}")
    assert by_id.status_code == 200
    assert by_id.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_admin_task1_multipart_create(admin_client) -> None:
    from app.core.config import get_settings

    get_settings.cache_clear()
    buf = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\0" * 20)
    response = await admin_client.post(
        "/admin/questions",
        data={
            "task_type": "task1",
            "description": "Describe the chart in at least 150 words.",
            "is_active": "true",
        },
        files={"image": ("test.png", buf, "image/png")},
    )
    assert response.status_code == 201, response.text
    j = response.json()
    assert j["task_type"] == "task1"
    assert j["task1_image_url"].startswith("/static/task1/")

    # static file is served
    path = j["task1_image_url"]
    static_r = await admin_client.get(path)
    assert static_r.status_code == 200
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_admin_task1_ai_context_roundtrip(admin_client) -> None:
    buf = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\0" * 20)
    ctx = {"chart_type": "Bar Chart", "topic": "Cars", "data": [{"country": "USA"}]}
    response = await admin_client.post(
        "/admin/questions",
        data={
            "task_type": "task1",
            "description": "Describe the chart.",
            "is_active": "true",
            "task1_ai_context": json.dumps(ctx),
        },
        files={"image": ("test.png", buf, "image/png")},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["task1_ai_context"] == ctx

    qid = body["id"]
    clear_r = await admin_client.patch(f"/admin/questions/{qid}", json={"task1_ai_context": None})
    assert clear_r.status_code == 200
    assert clear_r.json()["task1_ai_context"] is None


@pytest.mark.asyncio
async def test_admin_task1_rejects_bad_mime(admin_client) -> None:
    response = await admin_client.post(
        "/admin/questions",
        data={"task_type": "task1", "description": "Some text", "is_active": "true"},
        files={"image": ("x.exe", io.BytesIO(b"MZ" * 10), "application/octet-stream")},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_admin_generate_context_happy_path(admin_client, monkeypatch) -> None:
    from app.api.routes import admin_questions as route_mod

    async def _fake_generate(
        image_bytes: bytes,
        *,
        mime_type: str,
        description: str | None = None,
        http_client=None,
    ):
        assert image_bytes
        assert mime_type == "image/png"
        assert description == "Describe this chart."
        return {"chart_type": "Bar Chart", "topic": "Cars", "data": [], "key_trends": "USA highest"}

    monkeypatch.setattr(route_mod, "generate_task1_context_from_image", _fake_generate)

    resp = await admin_client.post(
        "/admin/questions/generate-context",
        data={"description": "Describe this chart."},
        files={"image": ("x.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\0" * 20), "image/png")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "task1_ai_context" in body
    assert body["task1_ai_context"]["chart_type"] == "Bar Chart"


@pytest.mark.asyncio
async def test_admin_generate_context_model_failure_returns_502(admin_client, monkeypatch) -> None:
    from app.api.routes import admin_questions as route_mod
    from app.services.model import OllamaVisionError

    async def _raise(*args, **kwargs):
        raise OllamaVisionError("broken")

    monkeypatch.setattr(route_mod, "generate_task1_context_from_image", _raise)

    resp = await admin_client.post(
        "/admin/questions/generate-context",
        files={"image": ("x.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\0" * 20), "image/png")},
    )
    assert resp.status_code == 502
    assert "failed" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_learner_forbidden_on_generate_context(auth_client) -> None:
    resp = await auth_client.post(
        "/admin/questions/generate-context",
        files={"image": ("x.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\0" * 20), "image/png")},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_patch_ai_context_rejected_for_task2(admin_client) -> None:
    create_r = await admin_client.post(
        "/admin/questions",
        json={"task_type": "task2", "question": "Task two only.", "is_active": True},
    )
    assert create_r.status_code == 201
    qid = create_r.json()["id"]
    patch_r = await admin_client.patch(
        f"/admin/questions/{qid}",
        json={"task1_ai_context": {"chart": True}},
    )
    assert patch_r.status_code == 422


@pytest.mark.asyncio
async def test_admin_patch_json(admin_client) -> None:
    create_r = await admin_client.post(
        "/admin/questions",
        json={"task_type": "task2", "question": "Original prompt.", "is_active": True},
    )
    qid = create_r.json()["id"]
    patch_r = await admin_client.patch(
        f"/admin/questions/{qid}",
        json={"question": "Updated prompt.", "is_active": False},
    )
    assert patch_r.status_code == 200
    assert patch_r.json()["question"] == "Updated prompt."
    assert patch_r.json()["is_active"] is False


@pytest.mark.asyncio
async def test_admin_delete_success(admin_client) -> None:
    create_r = await admin_client.post(
        "/admin/questions",
        json={"task_type": "task2", "question": "To be deleted.", "is_active": True},
    )
    qid = create_r.json()["id"]
    del_r = await admin_client.delete(f"/admin/questions/{qid}")
    assert del_r.status_code == 204
    get_r = await admin_client.get(f"/admin/questions/{qid}")
    assert get_r.status_code == 404


@pytest.mark.asyncio
async def test_admin_delete_blocked_when_submission_exists(admin_client, session_maker) -> None:
    create_r = await admin_client.post(
        "/admin/questions",
        json={"task_type": "task2", "question": "Pinned by submission.", "is_active": True},
    )
    qid = create_r.json()["id"]
    me = await admin_client.get("/auth/me")
    uid = me.json()["id"]

    async with session_maker() as session:
        session.add(
            EssaySubmission(
                user_id=uid,
                prompt_id=qid,
                essay_text="word " * 150,
                word_count=150,
                status="pending_evaluation",
            )
        )
        await session.commit()

    del_r = await admin_client.delete(f"/admin/questions/{qid}")
    assert del_r.status_code == 422
    assert "submission" in del_r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_filter_task_type(admin_client) -> None:
    r = await admin_client.get("/admin/questions", params={"task_type": "task2", "limit": 5})
    assert r.status_code == 200
    for item in r.json()["items"]:
        assert item["task_type"] == "task2"


@pytest.mark.asyncio
async def test_unauthenticated_admin_returns_401() -> None:
    """Route requires Bearer token (401 without token)."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def _override():
        async with sm() as session:
            yield session

    app.dependency_overrides[db_module.get_db_session] = _override
    app.dependency_overrides[deps_module.get_db_session] = _override
    async with sm() as session:
        await seed_initial_writing_questions(session)
        session.add(
            User(
                email="solo@example.com",
                password_hash="x",
                role="superadmin",
            )
        )
        await session.commit()

    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://testserver") as raw_client:
            response = await raw_client.get("/admin/questions")
            assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()
        await test_engine.dispose()
