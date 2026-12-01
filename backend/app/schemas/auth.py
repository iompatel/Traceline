"""
Pydantic schemas for authentication, users, and roles.

These schemas define the request/response contracts for the API.
Password hashes and internal fields are never exposed in responses.
"""

import base64
import binascii
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

# ── Auth ─────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200, pattern=r"^[^<>\x00-\x1f]+$")
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    # Self-service registration is limited to non-privileged roles.
    # Investigator, final approver, and admin accounts are invite-only and
    # must be granted by an existing administrator.
    role: Literal["reviewer", "viewer"] = "viewer"


# ── Users ────────────────────────────────────────────────────────


class UserResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    is_active: bool
    roles: list[str]
    created_at: datetime
    avatar: str | None = None

    model_config = {"from_attributes": True}


class LoginResponse(UserResponse):
    """Successful login payload, including the in-memory CSRF credential."""

    csrf_token: str


class UserListResponse(BaseModel):
    users: list[UserResponse]
    total: int


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    roles: list[str] = Field(default_factory=lambda: ["viewer"], min_length=1)


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    email: EmailStr | None = None
    is_active: bool | None = None


class RoleAssignRequest(BaseModel):
    roles: list[str] = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=8)
    new_password: str = Field(min_length=12, max_length=128)


class AdminPasswordResetRequest(BaseModel):
    """Admin-initiated reset: sets a new password and signs out every session."""

    new_password: str = Field(min_length=12, max_length=128)


class AvatarUpdateRequest(BaseModel):
    """Base64 data-URL avatar. Client resizes to ~128px; server caps size."""

    avatar: str = Field(
        min_length=30,
        max_length=400_000,
        pattern=r"^data:image/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=]+$",
    )

    @field_validator("avatar")
    @classmethod
    def validate_image_bytes(cls, value: str) -> str:
        header, encoded = value.split(",", 1)
        try:
            payload = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Avatar contains invalid base64 data") from exc
        if len(payload) > 256_000:
            raise ValueError("Avatar image is too large")
        valid_magic = (
            payload.startswith(b"\x89PNG\r\n\x1a\n")
            or payload.startswith(b"\xff\xd8\xff")
            or (payload.startswith(b"RIFF") and payload[8:12] == b"WEBP")
        )
        if not valid_magic:
            raise ValueError(f"Avatar bytes do not match {header.split(';')[0]}")
        return value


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
    csrf_token: str
