"""
Authentication service layer.

Handles user registration, login, logout, session management,
and current-user resolution. All security checks are performed here,
not in the route handlers.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)
from app.db.models import Role, User, UserRole
from app.db.models import Session as SessionModel

# Equalize the expensive password-verification path for unknown and known
# accounts so registration state is not exposed through response timing.
_DUMMY_PASSWORD_HASH = hash_password("traceline-dummy-password-never-valid")


class AuthService:
    """Business logic for authentication and session management."""

    def __init__(self, db: Session):
        self.db = db

    # ── Registration ─────────────────────────────────────────────

    def register_user(
        self,
        full_name: str,
        email: str,
        password: str,
        role_names: list[str] | None = None,
    ) -> User:
        """
        Create a new user with hashed password and default role.
        Raises ValueError if the email is already registered.
        """
        existing = self.db.execute(
            select(User).where(User.email == email.lower())
        ).scalar_one_or_none()
        if existing:
            raise ValueError("A user with this email already exists.")

        user = User(
            full_name=full_name.strip(),
            email=email.lower().strip(),
            password_hash=hash_password(password),
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()  # Generate user.id

        # Assign roles
        if role_names is None:
            role_names = ["viewer"]
        roles = self.db.execute(select(Role).where(Role.name.in_(role_names))).scalars().all()
        missing_roles = set(role_names) - {role.name for role in roles}
        if missing_roles:
            self.db.rollback()
            raise ValueError(f"Invalid roles: {', '.join(sorted(missing_roles))}")
        for role in roles:
            self.db.add(UserRole(user_id=user.id, role_id=role.id))

        self.db.commit()
        self.db.refresh(user)
        return user

    # ── Login ────────────────────────────────────────────────────

    def authenticate(self, email: str, password: str) -> User | None:
        """
        Verify credentials. Returns the User if valid, None otherwise.
        Also handles transparent password rehashing if parameters have changed.
        """
        user = self.db.execute(select(User).where(User.email == email.lower())).scalar_one_or_none()

        if user is None:
            verify_password(password, _DUMMY_PASSWORD_HASH)
            return None
        if not user.is_active:
            return None
        if not verify_password(password, user.password_hash):
            return None

        # Rehash if Argon2 parameters have been updated
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
            self.db.commit()

        return user

    def create_session(
        self,
        user: User,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[str, SessionModel]:
        """
        Create a server-side session. Returns (raw_token, session_record).
        The raw token is sent to the client as a cookie; only the hash is stored.
        """
        raw_token = generate_session_token()
        session = SessionModel(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            ip_address=ip_address,
            user_agent=user_agent[:500] if user_agent else None,
            expires_at=datetime.now(UTC) + timedelta(seconds=settings.SESSION_MAX_AGE_SECONDS),
        )
        self.db.add(session)
        self.db.commit()
        return raw_token, session

    # ── Session resolution ───────────────────────────────────────

    def get_user_by_session_token(self, raw_token: str) -> User | None:
        """
        Look up a user by their raw session token.
        Returns None if the session is expired, missing, or the user is inactive.
        """
        token_h = hash_token(raw_token)
        session = self.db.execute(
            select(SessionModel).where(
                SessionModel.token_hash == token_h,
                SessionModel.expires_at > datetime.now(UTC),
            )
        ).scalar_one_or_none()

        if session is None:
            return None

        user = self.db.execute(select(User).where(User.id == session.user_id)).scalar_one_or_none()

        if user is None or not user.is_active:
            return None

        return user

    # ── Logout ───────────────────────────────────────────────────

    def destroy_session(self, raw_token: str) -> bool:
        """Delete a session by its raw token. Returns True if a session was deleted."""
        token_h = hash_token(raw_token)
        session = self.db.execute(
            select(SessionModel).where(SessionModel.token_hash == token_h)
        ).scalar_one_or_none()
        if session:
            self.db.delete(session)
            self.db.commit()
            return True
        return False

    def destroy_all_user_sessions(self, user_id: uuid.UUID, *, commit: bool = True) -> int:
        """Delete all sessions for a user (e.g., on password change). Returns count."""
        sessions = (
            self.db.execute(select(SessionModel).where(SessionModel.user_id == user_id))
            .scalars()
            .all()
        )
        count = len(sessions)
        for s in sessions:
            self.db.delete(s)
        if commit:
            self.db.commit()
        return count

    # ── Password change ──────────────────────────────────────────

    def change_password(self, user: User, current_password: str, new_password: str) -> bool:
        """
        Change a user's password. Verifies the current password first.
        Destroys all existing sessions on success.
        """
        if not verify_password(current_password, user.password_hash):
            return False
        user.password_hash = hash_password(new_password)
        self.destroy_all_user_sessions(user.id, commit=False)
        return True
