"""Environment-based application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Validated configuration; secrets are never included in API responses."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_ignore_empty=True,
        extra="ignore",
    )

    app_name: str = "VigilAI API"
    app_version: str = "1.0.0"
    environment: str = Field(default="development", validation_alias="APP_ENV")
    api_prefix: str = "/api/v1"
    cors_allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    debug: bool = False
    database_url: SecretStr | None = Field(
        default=None, validation_alias="DATABASE_URL", repr=False
    )
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_api_key: SecretStr | None = Field(default=None, repr=False)
    llm_api_base_url: AnyHttpUrl | None = None
    llm_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    celery_broker_url: SecretStr | None = Field(default=None, repr=False)
    celery_result_backend: SecretStr | None = Field(default=None, repr=False)

    @property
    def background_processing_configured(self) -> bool:
        """Background submission is enabled only when both endpoints exist."""
        return self.celery_broker_url is not None and self.celery_result_backend is not None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once per process."""
    return Settings()

