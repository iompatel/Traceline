"""
User and role management API routes.

Only admins can list/create/update users and assign roles.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import Role, User, UserRole
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.auth.service import AuthService
from app.schemas.auth import (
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
    )


@router.get("", response_model=UserListResponse)
def list_users(
    _admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List all users. Admin only."""
    total = db.execute(select(func.count(User.id))).scalar() or 0
    users = db.execute(
        select(User).order_by(User.created_at.desc()).offset(skip).limit(limit)
    ).scalars().all()
    return UserListResponse(
        users=[_user_to_response(u) for u in users],
        total=total,
    )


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

    if body.full_name is not None:
        user.full_name = body.full_name
    if body.email is not None:
        user.email = body.email.lower()
    if body.is_active is not None:
        user.is_active = body.is_active
        # If deactivating, destroy all sessions
        if not body.is_active:
            service = AuthService(db)
            service.destroy_all_user_sessions(user.id)

    db.commit()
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

    # Validate role names
    roles = db.execute(select(Role).where(Role.name.in_(body.roles))).scalars().all()
    if len(roles) != len(body.roles):
        found = {r.name for r in roles}
        invalid = set(body.roles) - found
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid roles: {', '.join(invalid)}",
        )

    # Remove existing role assignments
    db.execute(
        UserRole.__table__.delete().where(UserRole.user_id == user_id)
    )

    # Add new role assignments
    for role in roles:
        db.add(UserRole(user_id=user.id, role_id=role.id))

    db.commit()
    db.refresh(user)
    return _user_to_response(user)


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
