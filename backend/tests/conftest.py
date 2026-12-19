import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://gac:gac@localhost:5432/gac")
os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use-in-production")
