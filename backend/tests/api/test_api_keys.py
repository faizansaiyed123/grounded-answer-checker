import uuid

import httpx
import pytest
from httpx import ASGITransport

from app.main import app


@pytest.fixture
async def db_engine_dispose():
    yield
    from app.db.session import engine

    await engine.dispose()


async def _register_and_login(client: httpx.AsyncClient) -> dict:
    email = f"user{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/register",
        json={"email": email, "password": "StrongPass123"},
    )
    response = await client.post(
        "/api/login",
        json={"email": email, "password": "StrongPass123"},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.anyio
async def test_create_api_key_happy_path(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/api-keys",
            json={"name": "My Key", "expires_in_days": 30},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["name"] == "My Key"
        assert data["key"].startswith("gac_live_")
        assert data["key_prefix"] == data["key"][:12]
        assert data["expires_at"] is not None


@pytest.mark.anyio
async def test_create_api_key_no_expiration(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/api-keys",
            json={"name": "No Expiry"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["expires_at"] is None


@pytest.mark.anyio
async def test_create_api_key_missing_name(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/api-keys",
            json={},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 422


@pytest.mark.anyio
async def test_create_api_key_no_auth(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/api-keys",
            json={"name": "No Auth"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_list_api_keys(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]

        # Create two keys
        await client.post(
            "/api/api-keys",
            json={"name": "Key One"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        await client.post(
            "/api/api-keys",
            json={"name": "Key Two"},
            headers={"Authorization": f"Bearer {access_token}"},
        )

        # List keys - raw key should NOT be in the response
        response = await client.get(
            "/api/api-keys",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert len(data) == 2
        for key in data:
            assert "key" not in key  # raw key never returned in list
            assert "key_prefix" in key
            assert "name" in key


@pytest.mark.anyio
async def test_revoke_api_key(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]

        # Create a key
        create_resp = await client.post(
            "/api/api-keys",
            json={"name": "To Revoke"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert create_resp.status_code == 200
        key_id = create_resp.json()["id"]
        raw_key = create_resp.json()["key"]

        # Revoke it
        response = await client.delete(
            f"/api/api-keys/{key_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "revoked"

        # The revoked key should no longer work for auth
        check_resp = await client.post(
            "/api/check",
            json={"context": "c", "answer": "a"},
            headers={"Authorization": f"Bearer {raw_key}"},
        )
        assert check_resp.status_code == 401


@pytest.mark.anyio
async def test_revoke_nonexistent_api_key(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.delete(
            "/api/api-keys/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 404


@pytest.mark.anyio
async def test_list_api_keys_empty_for_new_user(db_engine_dispose):
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.get(
            "/api/api-keys",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200
        assert response.json() == []
