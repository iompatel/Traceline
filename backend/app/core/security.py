"""
Password hashing and session-token utilities.

Uses Argon2id for password hashing — the recommended algorithm for
password storage (winner of the Password Hashing Competition).

Session tokens are generated using Python's `secrets` module and
stored as SHA-256 hashes to limit exposure if the sessions table
is compromised.
"""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# ── Password hashing ────────────────────────────────────────────
# Default Argon2id parameters are suitable for most applications.
_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """
    Verify a plaintext password against an Argon2id hash.
    Returns False on mismatch rather than raising an exception.
    """
    try:
        return _ph.verify(hashed, plain)
    except VerifyMismatchError:
        return False


def password_needs_rehash(hashed: str) -> bool:
    """Check if a stored hash should be re-hashed with updated parameters."""
    return _ph.check_needs_rehash(hashed)


# ── Session tokens ──────────────────────────────────────────────
def generate_session_token() -> str:
    """Generate a cryptographically secure random session token (64 hex chars)."""
    return secrets.token_hex(32)


def hash_token(token: str) -> str:
    """
    Hash a session token with SHA-256 for database storage.
    We never store the raw token — only its hash.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
