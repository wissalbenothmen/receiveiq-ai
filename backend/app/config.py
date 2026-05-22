from __future__ import annotations
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ReceiveIQ AI"
    DEBUG: bool = False
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/receiveiq"
    TEST_DATABASE_URL: str = "sqlite+aiosqlite:///:memory:"

    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini-2025-04-14"

    # DeepInfra Whisper Large v3 — Phase A per portfolio PDF spec.
    DEEPINFRA_API_KEY: str = ""
    DEEPINFRA_BASE_URL: str = "https://api.deepinfra.com/v1/openai"
    WHISPER_MODEL: str = "openai/whisper-large-v3"
    MOCK_WHISPER: bool = False

    AZURE_DI_ENDPOINT: str = ""
    AZURE_DI_KEY: str = ""
    AZURE_STORAGE_CONNECTION_STRING: str = ""
    AZURE_STORAGE_CONTAINER: str = "receiving-docs"

    VENDOR_WEIGHT_ON_TIME: float = 0.40
    VENDOR_WEIGHT_QTY_ACCURACY: float = 0.30
    VENDOR_WEIGHT_LABEL_COMPLIANCE: float = 0.20
    VENDOR_WEIGHT_DAMAGE_RATE: float = 0.10

    DISCREPANCY_CRITICAL_PCT: float = 20.0
    DISCREPANCY_MAJOR_PCT: float = 5.0
    CROSS_DOCK_WINDOW_HOURS: int = 4
    MAX_DWELL_MINUTES: int = 120

    # CORS / Rate limiting
    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]
    RATE_LIMIT_PER_MINUTE: int = 60

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        weak = {"change-me-in-production", "change-me-before-production", "secret", ""}
        if v.lower() in weak or len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 chars and not a known weak default")
        return v

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
