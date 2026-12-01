"""
FastAPI dependencies for authentication and authorization.

These dependencies extract the session cookie, resolve the current user,
and enforce role and case-membership checks on protected endpoints.
"""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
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

CASE_ROLE_TO_SYSTEM_ROLE = {
    "lead_investigator": "investigator",
    "investigator": "investigator",
    "reviewer": "reviewer",
    "approver": "approver",
    "viewer": "viewer",
}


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
    allowed_membership_roles: tuple[str, ...] | None = None,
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

    if allowed_membership_roles:
        if membership.membership_role not in allowed_membership_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Your role in this case does not permit this action. "
                    f"Allowed case roles: {', '.join(allowed_membership_roles)}"
                ),
            )
        # A case assignment may narrow a system role, but must never grant a
        # privilege the account does not hold globally.
        required_system_role = CASE_ROLE_TO_SYSTEM_ROLE.get(membership.membership_role)
        if required_system_role and not current_user.has_role(required_system_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your system role and case role do not authorize this action.",
            )

    return current_user
