from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # Application
    APP_NAME: str = "grounded-answer-checker"
    APP_VERSION: str = "0.1.0"

    # Database
    DATABASE_URL: str = Field(..., description="Async PostgreSQL URL (asyncpg driver)")

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT
    JWT_SECRET: str = Field(..., description="Secret for signing access/refresh tokens")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # AI provider
    AI_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1"

    # Rate limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # CORS
    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173"

    # Input limits
    MAX_CONTEXT_LENGTH: int = 12000
    MAX_ANSWER_LENGTH: int = 4000


settings = Settings()  # type: ignore[call-arg]  # required fields populated from environment
