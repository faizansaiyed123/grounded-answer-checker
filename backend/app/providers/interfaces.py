from abc import ABC, abstractmethod
from typing import Optional


class ProviderError(Exception):
    """Base error for AI provider failures."""


class ProviderUnavailable(ProviderError):
    """The AI provider is unavailable or returned an unusable response."""


class ProviderTimeout(ProviderError):
    """The AI provider request timed out."""


class AIProvider(ABC):
    """Abstract AI provider. Verification business logic depends only on this."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        temperature: float = 0.0,
    ) -> str:
        """Generate text from the provider and return it raw."""

    @abstractmethod
    async def aclose(self) -> None:
        """Release provider resources (HTTP client, etc.)."""
