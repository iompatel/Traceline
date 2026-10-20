"""
Pydantic schemas for authentication, users, and roles.

These schemas define the request/response contracts for the API.
Password hashes and internal fields are never exposed in responses.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


# ── Auth ─────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


# ── Users ────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    roles: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    users: list[UserResponse]
    total: int


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    roles: list[str] = Field(default_factory=lambda: ["viewer"])


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    email: EmailStr | None = None
    is_active: bool | None = None


class RoleAssignRequest(BaseModel):
    roles: list[str] = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=8)
    new_password: str = Field(min_length=8, max_length=128)


# ── Roles ────────────────────────────────────────────────────────

class RoleResponse(BaseModel):
    id: int
    name: str
    description: str | None

    model_config = {"from_attributes": True}


# ── Session info ─────────────────────────────────────────────────

class SessionInfo(BaseModel):
    """Returned by GET /auth/me — the current user's session information."""
    user: UserResponse
    expires_at: datetime
