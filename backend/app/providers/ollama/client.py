import httpx

from app.providers.interfaces import AIProvider, ProviderTimeout, ProviderUnavailable


class OllamaProvider(AIProvider):
    """Ollama provider backed by a local, self-hosted model."""

    def __init__(self, base_url: str, model: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        temperature: float = 0.0,
    ) -> str:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system is not None:
            payload["system"] = system
        payload["options"] = {"temperature": temperature}

        try:
            response = await self._client.post(f"{self.base_url}/api/generate", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(str(exc)) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(str(exc)) from exc

        if response.status_code >= 400:
            raise ProviderUnavailable(f"Ollama returned HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderUnavailable("Ollama returned non-JSON response") from exc

        text = data.get("response", "") or ""
        if not text.strip():
            raise ProviderUnavailable("Ollama returned an empty response")
        return text

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
