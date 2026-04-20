"""
Savvytch - Application Configuration
Loads settings from .env and provides typed access to all config values.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Database ──────────────────────────────────────────────
    DATABASE_URL: str = "postgresql://postgres:KSsrmu@127.0.0.1:5432/savvytch_db"

    # ── Redis / Celery ────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ── App ───────────────────────────────────────────────────
    APP_NAME: str = "Savvytch"
    DEBUG: bool = True

    # ── Best-Deal-Score Weights ───────────────────────────────
    WEIGHT_PRICE: float = 0.60
    WEIGHT_DELIVERY: float = 0.20
    WEIGHT_RATING: float = 0.20

    # ── Fuzzy-Match Threshold ─────────────────────────────────
    MATCH_THRESHOLD: float = 85.0  # minimum similarity %

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
