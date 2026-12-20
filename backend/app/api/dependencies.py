from typing import cast

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user_optional
from app.core.config import settings
from app.db.models.api_key import APIKey
from app.db.models.user import User
from app.db.session import get_session
from app.providers.interfaces import AIProvider
from app.providers.ollama.client import OllamaProvider
from app.services.verification import VerificationService


async def authenticate_api_key(request: Request, session: AsyncSession) -> User | None:
    """Authenticate via API key. Returns the user or None."""
    authorization = request.headers.get("authorization")
    if authorization is None or not authorization.startswith("Bearer "):
        return None
    api_key = authorization[len("Bearer ") :]

    key_prefix = api_key[:12]
    result = await session.execute(
        select(APIKey).where(
            APIKey.key_prefix == key_prefix,
            APIKey.revoked_at.is_(None),
        )
    )
    api_key_row = result.scalar_one_or_none()
    if api_key_row is None:
        return None
    if api_key_row.is_expired():
        return None

    from app.core.security import verify_api_key

    # Verify the full key against the stored hash
    if not verify_api_key(api_key, api_key_row.key_hash):
        return None

    # Update last_used_at
    from datetime import datetime, timezone

    api_key_row.last_used_at = datetime.now(timezone.utc)
    await session.commit()

    result = await session.execute(select(User).where(User.id == api_key_row.user_id))
    user = cast("User | None", result.scalar_one_or_none())
    if user is None or not user.is_active:
        return None
    return user


async def get_current_user(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    """Authenticate the current request via session token or API key.

    Tries session auth (Bearer <access_token>) first, then API key auth
    (Bearer gac_live_...). Returns the authenticated user or raises 401.
    """
    # Try session auth
    user = await get_current_user_optional(request, session)
    if user is not None:
        return user

    # Try API key auth
    user = await authenticate_api_key(request, session)
    if user is not None:
        return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )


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
