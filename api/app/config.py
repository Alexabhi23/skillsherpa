"""Application configuration from environment variables."""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

_IN_PYTEST = "PYTEST_CURRENT_TEST" in os.environ or any(
    "pytest" in arg for arg in sys.argv
)
if not _IN_PYTEST:
    _ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
    if _ROOT_ENV.exists():
        load_dotenv(_ROOT_ENV, override=False)


def _normalize_db_url(raw: str) -> str:
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    if raw.startswith("postgresql://"):
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw


class Settings:
    """Central configuration loaded from env vars."""

    def __init__(self) -> None:
        raw_db_url = os.getenv("DATABASE_URL") or "sqlite:///./skillsherpa.db"
        raw_unpooled = os.getenv("DATABASE_URL_UNPOOLED") or raw_db_url
        raw_expire = os.getenv("JWT_EXPIRE_MINUTES", "1440").strip()
        try:
            jwt_expire_minutes = int(raw_expire) if raw_expire else 1440
        except ValueError:
            jwt_expire_minutes = 1440
        raw_cors = os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://localhost:5173"
        )

        self.DATABASE_URL: str = _normalize_db_url(raw_db_url)
        self.DATABASE_URL_UNPOOLED: str = _normalize_db_url(raw_unpooled)
        self.SECRET_KEY: str = (
            os.getenv("SECRET_KEY") or "change-me-in-production-32-bytes!"
        )
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM") or "HS256"
        self.JWT_EXPIRE_MINUTES: int = jwt_expire_minutes
        self.COOKIE_SECURE: bool = (
            os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
        )
        self.COOKIE_SAMESITE: str = (
            (os.getenv("COOKIE_SAMESITE") or "lax").strip().lower()
        )
        self.AUTO_SEED_DEMO: bool = (
            os.getenv("AUTO_SEED_DEMO", "true").strip().lower() == "true"
        )
        self.LLM_PROVIDER: str = (os.getenv("LLM_PROVIDER") or "mock").strip().lower()
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
        self.GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
        self.NEON_AUTH_BASE_URL: str = os.getenv("NEON_AUTH_BASE_URL", "")
        self.NEON_AUTH_JWKS_URL: str = os.getenv("NEON_AUTH_JWKS_URL", "")
        self.NEON_AI_GATEWAY_BASE_URL: str = os.getenv("NEON_AI_GATEWAY_BASE_URL", "")
        self.NEON_AI_GATEWAY_TOKEN: str = os.getenv("NEON_AI_GATEWAY_TOKEN", "")
        self.NEON_AI_GATEWAY_MODEL: str = (
            os.getenv("NEON_AI_GATEWAY_MODEL") or "gemini-2.5-flash"
        )
        self.NEON_REALTIME_URL: str = os.getenv("NEON_REALTIME_URL", "")
        self.NEON_REALTIME_SECRET: str = os.getenv("NEON_REALTIME_SECRET", "")
        self.CORS_ORIGINS: list[str] = [
            o.strip() for o in raw_cors.split(",") if o.strip()
        ]
        self.RATE_LIMIT_AI: str = os.getenv("RATE_LIMIT_AI") or "20/minute"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
