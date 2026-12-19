from typing import cast

from fastapi import Request

from app.core.config import settings
from app.providers.interfaces import AIProvider
from app.providers.ollama.client import OllamaProvider
from app.services.verification import VerificationService


def get_provider(request: Request) -> AIProvider:
    """Resolve the AI provider for the current request."""
    provider = request.app.state.provider
    if provider is None:
        provider = OllamaProvider(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_MODEL,
        )
        request.app.state.provider = provider
    return cast(AIProvider, provider)


def get_verification_service(request: Request) -> VerificationService:
    """Resolve the verification service for the current request."""
    service = request.app.state.verification_service
    if service is None:
        service = VerificationService(provider=get_provider(request))
        request.app.state.verification_service = service
    return cast(VerificationService, service)
