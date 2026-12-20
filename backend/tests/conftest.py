import os

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://gac:gac@localhost:5432/gac")
os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use-in-production")


@pytest.fixture
async def db_engine_dispose():
    """Dispose the SQLAlchemy engine after each DB-backed test to avoid
    stale connections across pytest-asyncio event loops."""
    yield
    from app.db.session import engine

    await engine.dispose()
