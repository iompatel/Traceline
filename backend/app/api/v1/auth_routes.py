"""
Authentication API routes.

Handles login, logout, registration, current-user info, and password change.
Rate limiting is applied to the login endpoint.
"""

import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser, get_auth_service
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    SessionInfo,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

# ── Simple in-memory rate limiter for login ──────────────────────
# In production, use Redis or a middleware-based solution.
_login_attempts: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(identifier: str) -> None:
    """Raise 429 if too many login attempts from this identifier."""
    # Skip rate limiting in testing environment
    if settings.ENVIRONMENT == "testing":
        return

    now = time.time()
    window = settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS
    max_attempts = settings.LOGIN_RATE_LIMIT_ATTEMPTS

    # Clean old entries
    _login_attempts[identifier] = [
        t for t in _login_attempts[identifier] if t > now - window
    ]

    if len(_login_attempts[identifier]) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
        )

    _login_attempts[identifier].append(now)


def _set_session_cookie(response: Response, token: str) -> None:
    """Set the session cookie with secure attributes."""
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    """Remove the session cookie."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def _user_to_response(user) -> UserResponse:
    """Convert a User ORM instance to a UserResponse schema."""
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        roles=user.role_names,
        created_at=user.created_at,
    )


# ── Routes ───────────────────────────────────────────────────────

@router.post("/login", response_model=UserResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
):
    """
    Authenticate with email and password.
    On success, sets a secure HttpOnly session cookie.
    """
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    user = auth.authenticate(body.email, body.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token, _session = auth.create_session(
        user,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_session_cookie(response, token)
    return _user_to_response(user)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    auth: AuthService = Depends(get_auth_service),
):
    """
    Register a new user account.
    Only available when ALLOW_REGISTRATION is enabled.
    """
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is currently disabled.",
        )
    try:
        user = auth.register_user(body.full_name, body.email, body.password)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return _user_to_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
):
    """Destroy the current session and clear the cookie."""
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if token:
        auth.destroy_session(token)
    _clear_session_cookie(response)


@router.get("/me", response_model=SessionInfo)
def get_current_session(
    current_user: CurrentUser,
    request: Request,
    db: Session = Depends(get_db),
):
    """Return the current authenticated user and session info."""
    from sqlalchemy import select
    from app.db.models import Session as SessionModel
    from app.core.security import hash_token

    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    session = db.execute(
        select(SessionModel).where(SessionModel.token_hash == hash_token(token))
    ).scalar_one_or_none()

    return SessionInfo(
        user=_user_to_response(current_user),
        expires_at=session.expires_at if session else current_user.created_at,
    )


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    current_user: CurrentUser,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
):
    """Change the current user's password. Invalidates all sessions."""
    success = auth.change_password(current_user, body.current_password, body.new_password)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    _clear_session_cookie(response)
