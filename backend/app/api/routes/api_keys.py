from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import _get_current_user
from app.core.security import generate_api_key
from app.db.models.api_key import APIKey
from app.db.models.user import User
from app.db.session import get_session
from app.schemas.auth import (
    APIKeyCreateRequest,
    APIKeyCreateResponse,
    APIKeyResponse,
)

router = APIRouter()


@router.post("/api-keys", response_model=APIKeyCreateResponse, tags=["api-keys"])
async def create_api_key(
    body: APIKeyCreateRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(_get_current_user),
) -> APIKeyCreateResponse:
    """Create a new API key. The full raw key is returned only once."""
    full_key, key_prefix, key_hash = generate_api_key()

    expires_at = None
    if body.expires_in_days is not None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)

    api_key_row = APIKey(
        user_id=current_user.id,
        name=body.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        expires_at=expires_at,
    )
    session.add(api_key_row)
    await session.commit()

    return APIKeyCreateResponse(
        id=str(api_key_row.id),
        name=api_key_row.name,
        key=full_key,
        key_prefix=api_key_row.key_prefix,
        expires_at=api_key_row.expires_at,
        created_at=api_key_row.created_at,
    )


@router.get("/api-keys", response_model=list[APIKeyResponse], tags=["api-keys"])
async def list_api_keys(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(_get_current_user),
) -> list[APIKeyResponse]:
    """List metadata for the current user's API keys (no raw keys)."""
    result = await session.execute(
        select(APIKey).where(APIKey.user_id == current_user.id).order_by(APIKey.created_at.desc())
    )
    api_keys = result.scalars().all()
    return [
        APIKeyResponse(
            id=str(k.id),
            name=k.name,
            key_prefix=k.key_prefix,
            expires_at=k.expires_at,
            revoked_at=k.revoked_at,
            last_used_at=k.last_used_at,
            created_at=k.created_at,
        )
        for k in api_keys
    ]


@router.delete("/api-keys/{api_key_id}", tags=["api-keys"])
async def revoke_api_key(
    api_key_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(_get_current_user),
) -> dict[str, str]:
    """Revoke an API key."""
    try:
        key_uuid = UUID(api_key_id)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    result = await session.execute(
        select(APIKey).where(
            APIKey.id == key_uuid,
            APIKey.user_id == current_user.id,
        )
    )
    api_key_row = result.scalar_one_or_none()
    if api_key_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    api_key_row.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "revoked"}
