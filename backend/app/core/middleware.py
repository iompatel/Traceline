"""Application security middleware.

The frontend and API use an HttpOnly session cookie. Authenticated unsafe
requests additionally carry a session-bound HMAC token in ``X-CSRF-Token``.
This prevents a third-party origin from exercising ambient cookie authority.
"""

from collections.abc import Awaitable, Callable
from typing import Final

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.security import verify_csrf_token

_UNSAFE_METHODS: Final = {"POST", "PUT", "PATCH", "DELETE"}
_CSRF_EXEMPT_PATHS: Final = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
}


class CSRFMiddleware(BaseHTTPMiddleware):
    """Require a valid session-bound CSRF token on authenticated writes."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        active = settings.CSRF_ENABLED and settings.ENVIRONMENT != "testing"
        if (
            active
            and request.method in _UNSAFE_METHODS
            and request.url.path not in _CSRF_EXEMPT_PATHS
        ):
            session_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
            if session_token:
                csrf_token = request.headers.get("X-CSRF-Token", "")
                if not verify_csrf_token(session_token, csrf_token):
                    return JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "Invalid or missing CSRF token."},
                    )

        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply browser security and sensitive-response caching headers."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        if not settings.SECURITY_HEADERS_ENABLED:
            return response

        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["X-XSS-Protection"] = "0"
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        )
        headers["Cross-Origin-Opener-Policy"] = "same-origin"

        if request.url.path.startswith(("/api/docs", "/api/redoc", "/openapi.json")):
            headers["Content-Security-Policy"] = (
                "default-src 'none'; script-src 'self' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https://fastapi.tiangolo.com; "
                "font-src 'self' https://cdn.jsdelivr.net; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
            )
        else:
            headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )

        if request.url.path.startswith("/api/"):
            headers["Cache-Control"] = "no-store"
            headers["Pragma"] = "no-cache"

        if settings.ENVIRONMENT == "production":
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response
