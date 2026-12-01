"""
User and role management API routes.

Only admins can list/create/update users and assign roles.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import enforce_auth_limits
from app.core.security import hash_password
from app.db.models import Role, User, UserRole
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    AdminPasswordResetRequest,
    RoleAssignRequest,
    RoleResponse,
    UserCreateRequest,
    UserListResponse,
    UserResponse,
    UserUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["Users"])


def _user_to_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        roles=user.role_names,
        created_at=user.created_at,
        avatar=user.avatar,
    )


@router.get("", response_model=UserListResponse)
def list_users(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """List all users. Admin only."""
    total = db.execute(select(func.count(User.id))).scalar() or 0
    users = (
        db.execute(select(User).order_by(User.created_at.desc()).offset(skip).limit(limit))
        .scalars()
        .all()
    )
    return UserListResponse(
        users=[_user_to_response(u) for u in users],
        total=total,
    )


@router.get("/directory", response_model=UserListResponse)
def user_directory(
    _staff: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
    q: str | None = Query(None, max_length=200),
    limit: int = Query(100, ge=1, le=200),
):
    """Active-user directory used to grant case membership."""
    query = select(User).where(User.is_active.is_(True))
    if q and q.strip():
        needle = f"%{q.strip()}%"
        query = query.where((User.full_name.ilike(needle)) | (User.email.ilike(needle)))
    users = db.execute(query.order_by(User.full_name).limit(limit)).scalars().all()
    return UserListResponse(users=[_user_to_response(user) for user in users], total=len(users))


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreateRequest,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Create a new user with specified roles. Admin only."""
    service = AuthService(db)
    try:
        user = service.register_user(
            full_name=body.full_name,
            email=body.email,
            password=body.password,
            role_names=body.roles,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    AuditService(db).log(
        actor_id=_admin.id,
        action="create_user",
        resource_type="user",
        resource_id=user.id,
        after={"email": user.email, "roles": user.role_names},
    )
    db.commit()
    return _user_to_response(user)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: uuid.UUID,
    body: UserUpdateRequest,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Update a user's profile or active status. Admin only."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    before = {
        "full_name": user.full_name,
        "email": user.email,
        "is_active": user.is_active,
    }

    if body.full_name is not None:
        user.full_name = body.full_name
    if body.email is not None:
        user.email = body.email.lower()
    if body.is_active is not None:
        # An administrator must not be able to lock themselves out of the
        # system by deactivating their own account.
        if user.id == _admin.id and not body.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account.",
            )
        user.is_active = body.is_active
        # If deactivating, destroy all sessions
        if not body.is_active:
            service = AuthService(db)
            service.destroy_all_user_sessions(user.id, commit=False)

    AuditService(db).log(
        actor_id=_admin.id,
        action="update_user",
        resource_type="user",
        resource_id=user.id,
        before=before,
        after={
            "full_name": user.full_name,
            "email": user.email,
            "is_active": user.is_active,
        },
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That email address is already in use by another account.",
        )
    db.refresh(user)
    return _user_to_response(user)


@router.put("/{user_id}/roles", response_model=UserResponse)
def assign_roles(
    user_id: uuid.UUID,
    body: RoleAssignRequest,
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """Replace a user's roles. Admin only."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user_id == _admin.id and "admin" not in body.roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own administrator role.",
        )

    # Validate role names
    roles = db.execute(select(Role).where(Role.name.in_(body.roles))).scalars().all()
    if len(roles) != len(body.roles):
        found = {r.name for r in roles}
        invalid = set(body.roles) - found
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid roles: {', '.join(invalid)}",
        )

    before_roles = list(user.role_names)

    # Remove existing role assignments
    db.execute(delete(UserRole).where(UserRole.user_id == user_id))

    # Add new role assignments
    for role in roles:
        db.add(UserRole(user_id=user.id, role_id=role.id))

    AuditService(db).log(
        actor_id=_admin.id,
        action="assign_roles",
        resource_type="user",
        resource_id=user.id,
        before={"roles": before_roles},
        after={"roles": sorted(body.roles)},
    )

    db.commit()
    db.refresh(user)
    return _user_to_response(user)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def admin_reset_password(
    user_id: uuid.UUID,
    body: AdminPasswordResetRequest,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Admin-initiated password reset (account recovery). Sets a new password,
    signs the user out of every device, and records the action in the audit log.
    """
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    # Credential operation → strictest tier, keyed on the target account
    enforce_auth_limits(request, account_key=user.email)

    user.password_hash = hash_password(body.new_password)
    AuthService(db).destroy_all_user_sessions(user.id, commit=False)

    AuditService(db).log(
        actor_id=admin.id,
        action="admin_reset_password",
        resource_type="user",
        resource_id=user.id,
        before={"email": user.email},
        after={"email": user.email, "sessions_destroyed": True},
    )
    db.commit()


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Permanently delete a user account (admin only). Blocked when the account
    still owns referenced records (e.g. created cases / uploaded evidence) —
    deactivate instead in that case. Sessions and memberships cascade.
    """
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot delete your own account."
        )

    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    try:
        AuditService(db).log(
            actor_id=admin.id,
            action="delete_user",
            resource_type="user",
            resource_id=user.id,
            before={"email": user.email, "roles": user.role_names},
        )
        db.delete(user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user has created cases or uploaded evidence and cannot be deleted. Deactivate the account instead.",
        )
    return None


# ── Roles ────────────────────────────────────────────────────────

roles_router = APIRouter(prefix="/roles", tags=["Roles"])


@roles_router.get("", response_model=list[RoleResponse])
def list_roles(
    _user: CurrentUser,
    db: Session = Depends(get_db),
):
    """List available roles. Any authenticated user can view."""
    roles = db.execute(select(Role).order_by(Role.id)).scalars().all()
    return [RoleResponse.model_validate(r) for r in roles]
