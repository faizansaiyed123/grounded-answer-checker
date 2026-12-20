from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.models.refresh_session import RefreshSession
from app.db.models.user import User
from app.db.session import get_session
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter()


def _hash_token(token: str) -> str:
    import hashlib

    return hashlib.sha256(token.encode()).hexdigest()


async def _get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> User:
    authorization = request.headers.get("authorization")
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header",
        )
    token = authorization[len("Bearer ") :]
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        )
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    try:
        user_uuid = UUID(user_id)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    result = await session.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    return user


@router.post("/register", response_model=TokenResponse, tags=["auth"])
async def register(
    body: RegisterRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    result = await session.execute(select(User).where(User.email == body.email))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(email=body.email, password_hash=hash_password(body.password))
    session.add(user)
    await session.flush()

    refresh_token = create_refresh_token(str(user.id))
    session.add(
        RefreshSession(
            user_id=user.id,
            token_hash=_hash_token(refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
    )
    await session.commit()

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=refresh_token,
    )


@router.post("/login", response_model=TokenResponse, tags=["auth"])
async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    result = await session.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    refresh_token = create_refresh_token(str(user.id))
    session.add(
        RefreshSession(
            user_id=user.id,
            token_hash=_hash_token(refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
    )
    await session.commit()

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=refresh_token,
    )


@router.post("/refresh", response_model=TokenResponse, tags=["auth"])
async def refresh(
    body: RefreshRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    payload = decode_token(body.refresh_token)
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    try:
        user_uuid = UUID(user_id)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    token_hash = _hash_token(body.refresh_token)
    result = await session.execute(
        select(RefreshSession).where(
            RefreshSession.user_id == user_uuid,
            RefreshSession.token_hash == token_hash,
            RefreshSession.revoked_at.is_(None),
        )
    )
    session_row = result.scalar_one_or_none()
    if session_row is None or session_row.is_expired():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Rotate: revoke old refresh session, create a new one
    await session.execute(
        text("UPDATE refresh_sessions SET revoked_at = :now WHERE id = :id"),
        {"now": datetime.now(timezone.utc), "id": session_row.id},
    )
    new_refresh_token = create_refresh_token(str(user_uuid))
    session.add(
        RefreshSession(
            user_id=user_uuid,
            token_hash=_hash_token(new_refresh_token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
    )
    await session.commit()

    return TokenResponse(
        access_token=create_access_token(str(user_uuid)),
        refresh_token=new_refresh_token,
    )


@router.post("/logout", tags=["auth"])
async def logout(
    body: LogoutRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(_get_current_user),
) -> dict[str, str]:
    if body.refresh_token is not None:
        token_hash = _hash_token(body.refresh_token)
        result = await session.execute(
            select(RefreshSession).where(
                RefreshSession.user_id == current_user.id,
                RefreshSession.token_hash == token_hash,
            )
        )
        session_row = result.scalar_one_or_none()
        if session_row is not None and session_row.revoked_at is None:
            session_row.revoked_at = datetime.now(timezone.utc)
            await session.commit()
    return {"status": "logged out"}


@router.post("/logout-all", tags=["auth"])
async def logout_all(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(_get_current_user),
) -> dict[str, str]:
    result = await session.execute(
        select(RefreshSession).where(
            RefreshSession.user_id == current_user.id,
            RefreshSession.revoked_at.is_(None),
        )
    )
    for session_row in result.scalars().all():
        session_row.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "all sessions logged out"}
