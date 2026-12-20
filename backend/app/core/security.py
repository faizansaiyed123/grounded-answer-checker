import uuid
from datetime import datetime, timedelta, timezone

import argon2
from argon2.exceptions import VerifyMismatchError
from jose import JWTError, jwt  # type: ignore[import-untyped]

from app.core.config import settings

_pw_hasher = argon2.PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _pw_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against an Argon2id hash."""
    try:
        _pw_hasher.verify(hashed_password, plain_password)
        return True
    except VerifyMismatchError:
        return False


def create_access_token(subject: str) -> str:
    """Create a short-lived access token (JWT)."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": subject,
        "exp": expire,
        "type": "access",
    }
    return str(jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256"))  # type: ignore[no-any-return]


def create_refresh_token(subject: str) -> str:
    """Create a long-lived refresh token (JWT) with a unique jti claim."""
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": subject,
        "exp": expire,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
    }
    return str(jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256"))  # type: ignore[no-any-return]


def decode_token(token: str) -> dict | None:
    """Decode and validate a JWT, returning its payload or None."""
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])  # type: ignore[no-any-return]
    except JWTError:
        return None
