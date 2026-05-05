from httpx import AsyncClient


async def test_register_returns_token_and_user(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "password123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "new@example.com"
    assert body["user"]["id"] > 0
    assert body["user"]["role"] == "learner"


async def test_register_rejects_duplicate_email(async_client: AsyncClient) -> None:
    payload = {"email": "dup@example.com", "password": "password123"}
    first = await async_client.post("/auth/register", json=payload)
    assert first.status_code == 201

    second = await async_client.post("/auth/register", json=payload)
    assert second.status_code == 409


async def test_register_rejects_short_password(async_client: AsyncClient) -> None:
    response = await async_client.post(
        "/auth/register",
        json={"email": "short@example.com", "password": "123"},
    )
    assert response.status_code == 422


async def test_login_success(async_client: AsyncClient) -> None:
    await async_client.post(
        "/auth/register",
        json={"email": "login@example.com", "password": "password123"},
    )
    response = await async_client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": "password123"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["email"] == "login@example.com"


async def test_login_bad_credentials(async_client: AsyncClient) -> None:
    await async_client.post(
        "/auth/register",
        json={"email": "bad@example.com", "password": "password123"},
    )
    response = await async_client.post(
        "/auth/login",
        json={"email": "bad@example.com", "password": "wrongpass"},
    )
    assert response.status_code == 401


async def test_me_requires_auth(async_client: AsyncClient) -> None:
    response = await async_client.get("/auth/me")
    assert response.status_code == 401


async def test_me_returns_current_user(auth_client: AsyncClient) -> None:
    response = await auth_client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == "tester@example.com"
