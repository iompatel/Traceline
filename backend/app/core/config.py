"""
Application configuration using pydantic-settings.

All settings are loaded from environment variables or a .env file.
Secrets (SECRET_KEY, DATABASE_URL) must never be committed to version control.
"""

from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SECRET = "change-me-to-a-random-32-char-secret"
_DEFAULT_DATABASE_URL = "postgresql+psycopg://traceline:traceline@localhost:5432/traceline"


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
    SQL_ECHO: bool = False

    # ── Database ─────────────────────────────────────────────────
    DATABASE_URL: str = _DEFAULT_DATABASE_URL

    # ── Security ─────────────────────────────────────────────────
    SECRET_KEY: str = _DEFAULT_SECRET
    SESSION_MAX_AGE_SECONDS: int = 86400  # 24 hours
    SESSION_COOKIE_NAME: str = "traceline_session"
    COOKIE_SECURE: bool = False  # Set True in production (requires HTTPS)
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # A session-bound HMAC token is required for every authenticated state-
    # changing request. It is returned by login/session endpoints and kept in
    # browser memory, never in localStorage.
    CSRF_ENABLED: bool = True

    # Browser clients normally use the same-origin Next.js proxy. These origins
    # are only for direct API access during local development.
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    SECURITY_HEADERS_ENABLED: bool = True

    # ── Registration ─────────────────────────────────────────────
    ALLOW_REGISTRATION: bool = True
    SEED_DEMO_ACCOUNTS: bool = False

    # ── Rate limiting (tiered, all configurable) ─────────────────
    RATE_LIMIT_ENABLED: bool = True

    # AUTH tier — strictest. Per-IP window:
    RATE_LIMIT_AUTH_PER_IP: int = 10
    RATE_LIMIT_AUTH_WINDOW_SECONDS: int = 60
    # Per-account window + exponential backoff (no permanent lockout):
    RATE_LIMIT_AUTH_PER_ACCOUNT: int = 5
    RATE_LIMIT_AUTH_ACCOUNT_WINDOW_SECONDS: int = 300
    RATE_LIMIT_AUTH_BACKOFF_BASE_SECONDS: int = 30  # 1st violation blocks 30s
    RATE_LIMIT_AUTH_BACKOFF_MAX_SECONDS: int = 900  # cap: 15 minutes

    # PUBLIC tier — unauthenticated but costly endpoints (register, analyze)
    RATE_LIMIT_PUBLIC: int = 30
    RATE_LIMIT_PUBLIC_WINDOW_SECONDS: int = 60

    # USER tier — authenticated actions
    RATE_LIMIT_USER: int = 240
    RATE_LIMIT_USER_WINDOW_SECONDS: int = 60
    RATE_LIMIT_MAX_KEYS: int = 10_000

    # ── Durable database-backed processing worker ────────────────
    JOB_WORKER_ENABLED: bool = True
    JOB_POLL_INTERVAL_SECONDS: float = 2.0
    JOB_LEASE_SECONDS: int = 7200
    JOB_MAX_ATTEMPTS: int = 3

    # Expired server-side sessions are physically removed on this interval.
    SESSION_CLEANUP_INTERVAL_SECONDS: int = 3600

    # ── File storage ─────────────────────────────────────────────
    STORAGE_PATH: str = "./storage"
    EVIDENCE_SUBDIR: str = "evidence"
    EXPORTS_SUBDIR: str = "exports"
    MAX_UPLOAD_BYTES: int = 20 * 1024 * 1024  # 20 MB

    # ── Allowed upload formats (checked against content, not just extension) ──
    # Images are excluded: no OCR adapter exists yet, so an image upload would
    # only produce garbage text extraction. Re-add alongside OCR support.
    ALLOWED_EXTENSIONS: list[str] = [
        ".pdf",
        ".txt",
        ".log",
        ".eml",
        ".csv",
        ".docx",
    ]
    ALLOWED_MEDIA_TYPES: list[str] = [
        "application/pdf",
        "text/plain",
        "message/rfc822",
        "text/csv",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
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

    @model_validator(mode="after")
    def _fail_fast_on_unsafe_production(self) -> "Settings":
        """Refuse to boot in production with development defaults."""
        if self.ENVIRONMENT == "production":
            problems = []
            if self.SECRET_KEY == _DEFAULT_SECRET:
                problems.append("SECRET_KEY must be set to a secure random value")
            if self.DEBUG:
                problems.append("DEBUG must be False")
            if not self.COOKIE_SECURE:
                problems.append("COOKIE_SECURE must be True (HTTPS required)")
            if self.DATABASE_URL == _DEFAULT_DATABASE_URL:
                problems.append("DATABASE_URL must not use the development default")
            if self.SEED_DEMO_ACCOUNTS:
                problems.append("SEED_DEMO_ACCOUNTS must be False")
            if any("localhost" in origin or "127.0.0.1" in origin for origin in self.CORS_ORIGINS):
                problems.append("CORS_ORIGINS must contain only production origins")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


# Singleton — import this instance throughout the application.
settings = Settings()
