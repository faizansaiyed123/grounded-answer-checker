import uuid

import httpx
import pytest
from httpx import ASGITransport

from app.main import app


class _FakeProvider:
    async def generate(self, prompt, *, system=None, temperature=0.0):
        return "supported"

    async def aclose(self):
        return None


def _client_with_fake_provider():
    app.state.provider = _FakeProvider()
    app.state.verification_service = None
    return app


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
async def test_check_endpoint_happy_path(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/check",
            json={
                "context": "Acme was founded in 2015 and is headquartered in Mumbai.",
                "answer": "Acme was founded in 2015 and is headquartered in Delhi.",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["verdict"] in ("grounded", "partially_grounded", "not_grounded")
        assert 0.0 <= data["score"] <= 1.0
        assert len(data["claims"]) >= 1
        assert "X-Request-ID" in response.headers


@pytest.mark.anyio
async def test_check_endpoint_missing_context(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/check",
            json={"answer": "some answer"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 422


@pytest.mark.anyio
async def test_check_endpoint_empty_answer(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/check",
            json={"context": "some context", "answer": ""},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 422


@pytest.mark.anyio
async def test_check_endpoint_wrong_type(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        response = await client.post(
            "/api/check",
            json={"context": 123, "answer": "answer"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 422


@pytest.mark.anyio
async def test_check_endpoint_no_auth(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/check",
            json={"context": "context", "answer": "answer"},
        )
        assert response.status_code == 401
