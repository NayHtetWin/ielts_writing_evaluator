from __future__ import annotations

import os
import tempfile
from collections.abc import AsyncIterator

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
if "UPLOAD_DIR" not in os.environ:
    os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ielts_upload_")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("OLLAMA_BASE_URL", "http://localhost:11434")
os.environ.setdefault("OLLAMA_MODEL", "qwen2.5:latest")
os.environ.setdefault("OLLAMA_TIMEOUT_SECONDS", "30")
os.environ.setdefault("CORS_ORIGINS", "http://testserver")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api import deps as deps_module
from app.core import db as db_module
from app.core.config import get_settings
from app.main import app
from app.models import Base
from app.models.user import User
from app.services.seed import seed_initial_writing_questions


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> None:
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def engine():
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        future=True,
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest_asyncio.fixture
async def session_maker(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def async_client(
    session_maker: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    async def _override_get_db_session() -> AsyncIterator[AsyncSession]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[db_module.get_db_session] = _override_get_db_session
    app.dependency_overrides[deps_module.get_db_session] = _override_get_db_session

    async with session_maker() as session:
        await seed_initial_writing_questions(session)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def auth_client(async_client: AsyncClient) -> AsyncClient:
    response = await async_client.post(
        "/auth/register",
        json={"email": "tester@example.com", "password": "password123"},
    )
    assert response.status_code == 201, response.text
    token = response.json()["access_token"]
    async_client.headers.update({"Authorization": f"Bearer {token}"})
    return async_client


@pytest_asyncio.fixture
async def admin_client(
    async_client: AsyncClient,
    session_maker: async_sessionmaker,
) -> AsyncClient:
    response = await async_client.post(
        "/auth/register",
        json={"email": "superuser@example.com", "password": "password123"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    user_id = body["user"]["id"]
    async with session_maker() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.role = "superadmin"
        await session.commit()
    token = body["access_token"]
    async_client.headers.clear()
    async_client.headers.update({"Authorization": f"Bearer {token}"})
    return async_client
