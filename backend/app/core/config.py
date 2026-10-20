"""
Application configuration using pydantic-settings.

All settings are loaded from environment variables or a .env file.
Secrets (SECRET_KEY, DATABASE_URL) must never be committed to version control.
"""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the TraceLine backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "TraceLine"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "testing", "production"] = "development"
    DEBUG: bool = True

    # ── Database ─────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+psycopg://traceline:traceline@localhost:5432/traceline"

    # ── Security ─────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-to-a-random-32-char-secret"
    SESSION_MAX_AGE_SECONDS: int = 86400  # 24 hours
    SESSION_COOKIE_NAME: str = "traceline_session"
    COOKIE_SECURE: bool = False  # Set True in production (requires HTTPS)
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # ── Registration ─────────────────────────────────────────────
    ALLOW_REGISTRATION: bool = True

    # ── Rate limiting ────────────────────────────────────────────
    LOGIN_RATE_LIMIT_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300  # 5 minutes

    # ── File storage ─────────────────────────────────────────────
    STORAGE_PATH: str = "./storage"
    EVIDENCE_SUBDIR: str = "evidence"
    EXPORTS_SUBDIR: str = "exports"
    MAX_UPLOAD_BYTES: int = 20 * 1024 * 1024  # 20 MB

    # ── Allowed upload formats (checked against content, not just extension) ──
    ALLOWED_EXTENSIONS: list[str] = [
        ".pdf", ".txt", ".eml", ".csv", ".docx", ".png", ".jpg", ".jpeg", ".tiff",
    ]
    ALLOWED_MEDIA_TYPES: list[str] = [
        "application/pdf",
        "text/plain",
        "message/rfc822",
        "text/csv",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "image/png",
        "image/jpeg",
        "image/tiff",
    ]

    # ── NLP ──────────────────────────────────────────────────────
    SPACY_MODEL: str = "en_core_web_sm"

    # ── Derived paths ────────────────────────────────────────────
    @property
    def evidence_storage_path(self) -> Path:
        return Path(self.STORAGE_PATH) / self.EVIDENCE_SUBDIR

    @property
    def exports_storage_path(self) -> Path:
        return Path(self.STORAGE_PATH) / self.EXPORTS_SUBDIR


# Singleton — import this instance throughout the application.
settings = Settings()
