"""
Tiered in-memory rate limiting with sliding windows and exponential backoff.

Tiers:
- AUTH   — strictest: per-IP window + per-ACCOUNT window with exponential
           backoff on repeated failures (no permanent lockout; the block
           doubles with each violation, capped).
- PUBLIC — moderate: per-IP window for unauthenticated-but-expensive routes
           (registration, NLP analyzer).
- USER   — loose: per-IP window for authenticated actions.

All thresholds come from Settings (nothing hardcoded). The store is
process-local; swap `RateLimitStore` for Redis in a multi-worker deployment.
"""

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from app.core.config import settings


class RateLimitStore:
    """Thread-safe in-memory sliding-window + backoff store."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._blocked_until: dict[str, float] = {}
        self._violations: dict[str, int] = defaultdict(int)
        self._last_seen: dict[str, float] = {}

    def _prune(self, key: str, window: float, now: float) -> None:
        q = self._hits[key]
        while q and q[0] <= now - window:
            q.popleft()

    def check_window(self, key: str, limit: int, window: float) -> tuple[bool, float]:
        """Sliding-window check. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            self._touch_and_evict(key, now)
            # respect an active exponential backoff block first
            until = self._blocked_until.get(key, 0.0)
            if until > now:
                return False, until - now
            self._prune(key, window, now)
            if len(self._hits[key]) >= limit:
                return False, max(1.0, self._hits[key][0] + window - now)
            self._hits[key].append(now)
            return True, 0.0

    def check_block(self, key: str) -> tuple[bool, float]:
        """Return whether an account is outside an active backoff lease."""
        now = time.monotonic()
        with self._lock:
            self._touch_and_evict(key, now)
            until = self._blocked_until.get(key, 0.0)
            if until > now:
                return False, until - now
            self._blocked_until.pop(key, None)
            return True, 0.0

    def register_failure(
        self,
        key: str,
        threshold: int,
        window: float,
        base: float,
        maximum: float,
    ) -> float:
        """Record a failed login and back off only after the configured threshold."""
        now = time.monotonic()
        with self._lock:
            self._touch_and_evict(key, now)
            self._prune(key, window, now)
            self._hits[key].append(now)
            if len(self._hits[key]) < threshold:
                return 0.0
            self._hits[key].clear()
            n = self._violations[key] + 1
            self._violations[key] = n
            duration = min(base * (2 ** (n - 1)), maximum)
            self._blocked_until[key] = now + duration
            return duration

    def register_violation(self, key: str, base: float, maximum: float) -> float:
        """
        Exponential backoff: each successive violation doubles the block,
        starting at `base` seconds, capped at `maximum`. Reset on success.
        Returns the block duration applied.
        """
        now = time.monotonic()
        with self._lock:
            n = self._violations[key] + 1
            self._violations[key] = n
            duration = min(base * (2 ** (n - 1)), maximum)
            self._blocked_until[key] = now + duration
            return duration

    def clear_violations(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
            self._violations.pop(key, None)
            self._blocked_until.pop(key, None)
            self._last_seen.pop(key, None)

    def _touch_and_evict(self, key: str, now: float) -> None:
        """Bound attacker-controlled key cardinality in the in-memory fallback."""
        self._last_seen[key] = now
        overflow = len(self._last_seen) - settings.RATE_LIMIT_MAX_KEYS
        if overflow <= 0:
            return
        for stale_key, _ in sorted(self._last_seen.items(), key=lambda item: item[1])[:overflow]:
            if stale_key == key:
                continue
            self._last_seen.pop(stale_key, None)
            self._hits.pop(stale_key, None)
            self._blocked_until.pop(stale_key, None)
            self._violations.pop(stale_key, None)


store = RateLimitStore()


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _reject(retry_after: float, scope: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many requests. Please slow down and try again shortly.",
        headers={
            "Retry-After": str(max(1, int(round(retry_after)))),
            "X-RateLimit-Scope": scope,
        },
    )


def _limits_active() -> bool:
    return settings.RATE_LIMIT_ENABLED and settings.ENVIRONMENT != "testing"


def enforce_ip_limit(scope: str, limit: int, window: float, request: Request) -> None:
    """Plain per-IP sliding window. Raises 429 when exceeded."""
    if not _limits_active():
        return
    allowed, retry_after = store.check_window(f"{scope}:ip:{_client_ip(request)}", limit, window)
    if not allowed:
        raise _reject(retry_after, scope)


def enforce_auth_limits(request: Request, account_key: str | None) -> None:
    """
    Auth tier: per-IP window plus per-account window with exponential
    backoff. Call `report_auth_failure` on failed attempts and
    `report_auth_success` after a valid login so legitimate users are
    never punished beyond the normal window.
    """
    if not _limits_active():
        return
    enforce_ip_limit(
        "auth", settings.RATE_LIMIT_AUTH_PER_IP, settings.RATE_LIMIT_AUTH_WINDOW_SECONDS, request
    )
    if account_key:
        allowed, retry_after = store.check_block(_auth_account_key(account_key, request))
        if not allowed:
            raise _reject(retry_after, "auth:account")


def _auth_account_key(account_key: str, request: Request) -> str:
    """Scope backoff to account + source so strangers cannot globally lock an account."""
    return f"auth:acct:{account_key.lower()}:ip:{_client_ip(request)}"


def report_auth_failure(account_key: str, request: Request) -> float:
    """Record a failure; backoff starts only after the configured threshold."""
    return store.register_failure(
        _auth_account_key(account_key, request),
        threshold=settings.RATE_LIMIT_AUTH_PER_ACCOUNT,
        window=settings.RATE_LIMIT_AUTH_ACCOUNT_WINDOW_SECONDS,
        base=settings.RATE_LIMIT_AUTH_BACKOFF_BASE_SECONDS,
        maximum=settings.RATE_LIMIT_AUTH_BACKOFF_MAX_SECONDS,
    )


def report_auth_success(account_key: str, request: Request) -> None:
    store.clear_violations(_auth_account_key(account_key, request))


# ── FastAPI dependency factories ────────────────────────────────


def public_rate_limit(scope: str = "public"):
    """Moderate per-IP limit for unauthenticated but costly endpoints."""

    def _dep(request: Request) -> None:
        enforce_ip_limit(
            scope,
            settings.RATE_LIMIT_PUBLIC,
            settings.RATE_LIMIT_PUBLIC_WINDOW_SECONDS,
            request,
        )

    return _dep


def user_rate_limit(request: Request) -> None:
    """Loose per-IP limit applied to authenticated actions."""
    enforce_ip_limit(
        "user",
        settings.RATE_LIMIT_USER,
        settings.RATE_LIMIT_USER_WINDOW_SECONDS,
        request,
    )
