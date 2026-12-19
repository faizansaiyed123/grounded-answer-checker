import httpx
import pytest

from app.providers.interfaces import ProviderTimeout, ProviderUnavailable
from app.providers.ollama.client import OllamaProvider


def _make_handler(status_code=200, json=None, text=None, exc=None):
    async def handler(request):
        if exc is not None:
            raise exc
        return httpx.Response(status_code, json=json, text=text)

    return handler


@pytest.mark.anyio
async def test_ollama_generate_returns_response_text():
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            _make_handler(status_code=200, json={"response": "supported"})
        )
    ) as client:
        provider._client = client
        result = await provider.generate("Is this grounded?")
    assert result == "supported"


@pytest.mark.anyio
async def test_ollama_provider_unavailable_when_down():
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_make_handler(status_code=500, text="Internal Server Error"))
    ) as client:
        provider._client = client
        with pytest.raises(ProviderUnavailable):
            await provider.generate("Is this grounded?")


@pytest.mark.anyio
async def test_ollama_malformed_json_raises():
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_make_handler(status_code=200, text="not json"))
    ) as client:
        provider._client = client
        with pytest.raises(ProviderUnavailable):
            await provider.generate("Is this grounded?")


@pytest.mark.anyio
async def test_ollama_timeout_raises_provider_timeout():
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_make_handler(exc=httpx.ConnectTimeout("connect timed out")))
    ) as client:
        provider._client = client
        with pytest.raises(ProviderTimeout):
            await provider.generate("Is this grounded?")


@pytest.mark.anyio
async def test_ollama_empty_response_raises_unavailable():
    provider = OllamaProvider(base_url="http://ollama:11434", model="llama3.1")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_make_handler(status_code=200, json={"response": ""}))
    ) as client:
        provider._client = client
        with pytest.raises(ProviderUnavailable):
            await provider.generate("Is this grounded?")
