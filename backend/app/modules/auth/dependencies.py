"""
FastAPI dependencies for authentication and authorization.

These dependencies extract the session cookie, resolve the current user,
and enforce role and case-membership checks on protected endpoints.
"""

import uuid
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.db.models import CaseMembership, User
from app.modules.auth.service import AuthService


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """
    Resolve the currently authenticated user from the session cookie.
    Raises 401 if no valid session exists.
    """
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    service = AuthService(db)
    user = service.get_user_by_session_token(token)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        )
    return user


# Type alias for cleaner route signatures
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*role_names: str):
    """
    Dependency factory: ensures the current user has at least one of the
    specified roles. Use as Depends(require_role("admin", "investigator")).
    """
    def _check(current_user: CurrentUser) -> User:
        if not any(current_user.has_role(r) for r in role_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(role_names)}",
            )
        return current_user
    return _check


def require_case_access(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    required_membership_role: str | None = None,
) -> User:
    """
    Verify the current user has access to the specified case.
    Admins bypass membership checks but this is auditable.
    """
    # Admins can access any case (auditable)
    if current_user.has_role("admin"):
        return current_user

    from sqlalchemy import select
    query = select(CaseMembership).where(
        CaseMembership.case_id == case_id,
        CaseMembership.user_id == current_user.id,
    )
    membership = db.execute(query).scalar_one_or_none()

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this case.",
        )

    if required_membership_role and membership.membership_role != required_membership_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires case membership role: {required_membership_role}",
        )

    return current_user


def get_case_membership(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> CaseMembership | None:
    """Get the current user's membership for a specific case, or None."""
    from sqlalchemy import select
    return db.execute(
        select(CaseMembership).where(
            CaseMembership.case_id == case_id,
            CaseMembership.user_id == current_user.id,
        )
    ).scalar_one_or_none()
