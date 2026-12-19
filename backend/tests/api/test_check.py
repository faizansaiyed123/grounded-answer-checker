from fastapi.testclient import TestClient

from app.main import app


class _FakeProvider:
    async def generate(self, prompt, *, system=None, temperature=0.0):
        return "supported"

    async def aclose(self):
        return None


def _client_with_fake_provider():
    app.state.provider = _FakeProvider()
    app.state.verification_service = None
    return TestClient(app)


def test_check_endpoint_happy_path():
    client = _client_with_fake_provider()
    response = client.post(
        "/api/v1/check",
        json={
            "context": "Acme was founded in 2015 and is headquartered in Mumbai.",
            "answer": "Acme was founded in 2015 and is headquartered in Delhi.",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["verdict"] in ("grounded", "partially_grounded", "not_grounded")
    assert 0.0 <= data["score"] <= 1.0
    assert len(data["claims"]) >= 1
    assert "X-Request-ID" in response.headers


def test_check_endpoint_missing_context():
    client = _client_with_fake_provider()
    response = client.post(
        "/api/v1/check",
        json={"answer": "some answer"},
    )
    assert response.status_code == 422


def test_check_endpoint_empty_answer():
    client = _client_with_fake_provider()
    response = client.post(
        "/api/v1/check",
        json={"context": "some context", "answer": ""},
    )
    assert response.status_code == 422


def test_check_endpoint_wrong_type():
    client = _client_with_fake_provider()
    response = client.post(
        "/api/v1/check",
        json={"context": 123, "answer": "answer"},
    )
    assert response.status_code == 422
