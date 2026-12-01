"""
Authentication API routes.

Handles login, logout, registration, current-user info, and password change.
Rate limiting is applied to the login endpoint.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import (
    enforce_auth_limits,
    report_auth_failure,
    report_auth_success,
    user_rate_limit,
)
from app.core.security import generate_csrf_token
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import CurrentUser, get_auth_service
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    AvatarUpdateRequest,
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    SessionInfo,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
        avatar=user.avatar,
    )


# ── Routes ───────────────────────────────────────────────────────


@router.post("/login", response_model=LoginResponse)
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

    # Tiered auth limits: per-IP window + per-account window with
    # exponential backoff (never a permanent lockout).
    enforce_auth_limits(request, account_key=body.email)

    user = auth.authenticate(body.email, body.password)
    if user is None:
        retry_after = report_auth_failure(body.email, request)
        headers = {"Retry-After": str(max(1, int(retry_after)))} if retry_after > 0 else None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers=headers,
        )
    report_auth_success(body.email, request)

    AuditService(auth.db).log(
        actor_id=user.id,
        action="login",
        resource_type="session",
        resource_id=user.id,
        ip_address=client_ip,
        after={"user_agent": request.headers.get("user-agent", "")[:500]},
    )
    token, _session = auth.create_session(
        user,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_session_cookie(response, token)
    user_response = _user_to_response(user)
    return LoginResponse(
        **user_response.model_dump(),
        csrf_token=generate_csrf_token(token),
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    auth: AuthService = Depends(get_auth_service),
):
    """
    Register a reviewer or viewer account. Investigator, approver, and admin
    privileges are invite-only.
    Only available when ALLOW_REGISTRATION is enabled.
    """
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is currently disabled.",
        )
    enforce_auth_limits(request, account_key=body.email)
    try:
        user = auth.register_user(body.full_name, body.email, body.password, role_names=[body.role])
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    AuditService(auth.db).log(
        actor_id=user.id,
        action="register",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        after={"email": user.email, "roles": user.role_names},
    )
    auth.db.commit()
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
        user = auth.get_user_by_session_token(token)
        if user:
            AuditService(auth.db).log(
                actor_id=user.id,
                action="logout",
                resource_type="session",
                resource_id=user.id,
                ip_address=request.client.host if request.client else None,
            )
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

    from app.core.security import hash_token
    from app.db.models import Session as SessionModel

    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    session = db.execute(
        select(SessionModel).where(SessionModel.token_hash == hash_token(token))
    ).scalar_one_or_none()

    return SessionInfo(
        user=_user_to_response(current_user),
        expires_at=session.expires_at if session else current_user.created_at,
        csrf_token=generate_csrf_token(token),
    )


@router.put("/avatar", response_model=UserResponse)
def update_avatar(
    body: AvatarUpdateRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    _limit=Depends(user_rate_limit),
):
    """Set or replace the profile picture (small base64 data URL)."""
    had_avatar = current_user.avatar is not None
    current_user.avatar = body.avatar
    AuditService(db).log(
        actor_id=current_user.id,
        action="update_avatar",
        resource_type="user",
        resource_id=current_user.id,
        before={"had_avatar": had_avatar},
        after={"had_avatar": True},
    )
    db.commit()
    db.refresh(current_user)
    return _user_to_response(current_user)


@router.delete("/avatar", response_model=UserResponse)
def remove_avatar(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    _limit=Depends(user_rate_limit),
):
    current_user.avatar = None
    AuditService(db).log(
        actor_id=current_user.id,
        action="remove_avatar",
        resource_type="user",
        resource_id=current_user.id,
        before={"had_avatar": True},
        after={"had_avatar": False},
    )
    db.commit()
    db.refresh(current_user)
    return _user_to_response(current_user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    current_user: CurrentUser,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
):
    """Change the current user's password. Invalidates all sessions."""
    enforce_auth_limits(request, account_key=current_user.email)
    success = auth.change_password(current_user, body.current_password, body.new_password)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    AuditService(auth.db).log(
        actor_id=current_user.id,
        action="change_password",
        resource_type="user",
        resource_id=current_user.id,
        ip_address=request.client.host if request.client else None,
        after={"sessions_destroyed": True},
    )
    auth.db.commit()
    _clear_session_cookie(response)
