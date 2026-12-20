import uuid

import httpx
import pytest
from httpx import ASGITransport

from app.main import app


@pytest.fixture
async def db_engine_dispose():
    """Dispose the SQLAlchemy engine after each DB-backed test to avoid
    stale connections across pytest-asyncio event loops."""
    yield
    from app.db.session import engine

    await engine.dispose()


async def _register_unique(client: httpx.AsyncClient, suffix: str | None = None) -> dict:
    if suffix is None:
        suffix = uuid.uuid4().hex[:8]
    email = f"user{suffix}@example.com"
    response = await client.post(
        "/api/register",
        json={"email": email, "password": "StrongPass123"},
    )
    assert response.status_code == 200, response.text
    return {"email": email, **response.json()}


@pytest.mark.anyio
async def test_register_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        assert data["access_token"]
        assert data["refresh_token"]


@pytest.mark.anyio
async def test_register_duplicate_email(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        response = await client.post(
            "/api/register",
            json={"email": data["email"], "password": "StrongPass123"},
        )
        assert response.status_code == 409, response.text


@pytest.mark.anyio
async def test_register_missing_fields(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/register", json={"email": "a@example.com"})
        assert response.status_code == 422


@pytest.mark.anyio
async def test_register_weak_password(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/register", json={"email": "weak@example.com", "password": "short"}
        )
        assert response.status_code == 422


@pytest.mark.anyio
async def test_login_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        response = await client.post(
            "/api/login",
            json={"email": data["email"], "password": "StrongPass123"},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert "access_token" in result
        assert "refresh_token" in result


@pytest.mark.anyio
async def test_login_wrong_password(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        response = await client.post(
            "/api/login",
            json={"email": data["email"], "password": "WrongPass123"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_login_nonexistent_user(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/login",
            json={"email": "nope@example.com", "password": "StrongPass123"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_refresh_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        refresh_token = data["refresh_token"]
        response = await client.post(
            "/api/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert "access_token" in result
        assert "refresh_token" in result
        # Rotated: old refresh token no longer works
        response2 = await client.post(
            "/api/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response2.status_code == 401


@pytest.mark.anyio
async def test_refresh_invalid_token(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/refresh", json={"refresh_token": "not-a-token"})
        assert response.status_code == 401


@pytest.mark.anyio
async def test_logout_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        access_token = data["access_token"]
        response = await client.post(
            "/api/logout",
            json={"refresh_token": data["refresh_token"]},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text


@pytest.mark.anyio
async def test_logout_all_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        data = await _register_unique(client)
        access_token = data["access_token"]
        response = await client.post(
            "/api/logout-all",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text


@pytest.mark.anyio
async def test_logout_without_auth(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/logout", json={"refresh_token": "x"})
        assert response.status_code == 401
