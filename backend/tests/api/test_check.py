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


class _FailingProvider:
    async def generate(self, prompt, *, system=None, temperature=0.0):
        from app.providers.interfaces import ProviderError

        raise ProviderError("provider down")

    async def aclose(self):
        return None


class _UnparseableProvider:
    async def generate(self, prompt, *, system=None, temperature=0.0):
        return "maybe"

    async def aclose(self):
        return None


def _client_with_fake_provider():
    app.state.provider = _FakeProvider()
    app.state.verification_service = None
    return app


def _client_with_failing_provider():
    app.state.provider = _FailingProvider()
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


async def _create_api_key(client: httpx.AsyncClient, access_token: str) -> str:
    response = await client.post(
        "/api/api-keys",
        json={"name": "Check Key"},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.status_code == 200, response.text
    return response.json()["key"]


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


@pytest.mark.anyio
async def test_check_endpoint_with_api_key(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]
        api_key = await _create_api_key(client, access_token)

        response = await client.post(
            "/api/check",
            json={
                "context": "Acme was founded in 2015 and is headquartered in Mumbai.",
                "answer": "Acme was founded in 2015.",
            },
            headers={"Authorization": f"Bearer {api_key}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["verdict"] in ("grounded", "partially_grounded", "not_grounded")


@pytest.mark.anyio
async def test_check_endpoint_with_invalid_api_key(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/check",
            json={"context": "context", "answer": "answer"},
            headers={"Authorization": "Bearer gac_live_invalid_key_12345"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_check_endpoint_with_expired_jwt(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/check",
            json={"context": "context", "answer": "answer"},
            headers={
                "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ0ZXN0IiwidHlwZSI6ImFjY2VzcyIsImV4cCI6MTAwMDAwMDAwMH0.invalid"
            },
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_check_endpoint_with_refresh_token_as_access(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        refresh_token = tokens["refresh_token"]

        response = await client.post(
            "/api/check",
            json={"context": "context", "answer": "answer"},
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        assert response.status_code == 401


@pytest.mark.anyio
async def test_check_endpoint_provider_failure_returns_unable_to_verify(db_engine_dispose):
    transport = ASGITransport(app=_client_with_failing_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]

        response = await client.post(
            "/api/check",
            json={
                "context": "Acme was founded in 2015.",
                "answer": "Acme was founded in 2015.",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["verdict"] == "unable_to_verify"
        assert data["score"] == 0.0
        assert data["claims"] == []


@pytest.mark.anyio
async def test_check_endpoint_no_verifiable_claims(db_engine_dispose):
    transport = ASGITransport(app=_client_with_fake_provider())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        tokens = await _register_and_login(client)
        access_token = tokens["access_token"]

        response = await client.post(
            "/api/check",
            json={
                "context": "Some context here.",
                "answer": "Hi",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["verdict"] == "unable_to_verify"
        assert data["score"] == 0.0
        assert data["claims"] == []
