"""
Unit tests for core security utilities.
"""

from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_token,
    verify_csrf_token,
    verify_password,
)
from app.modules.reports.service import ReportService


class TestPasswordHashing:
    """Tests for Argon2id password hashing and verification."""

    def test_hash_and_verify_correct(self):
        pw = "SecurePassword@123"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("CorrectPassword@1")
        assert verify_password("WrongPassword@2", hashed) is False

    def test_hash_is_argon2id(self):
        hashed = hash_password("TestPassword@123")
        assert hashed.startswith("$argon2id$")

    def test_different_hashes_for_same_password(self):
        pw = "SamePassword@123"
        h1 = hash_password(pw)
        h2 = hash_password(pw)
        assert h1 != h2  # Different salts

    def test_empty_password_rejected_by_verify(self):
        hashed = hash_password("RealPassword@123")
        assert verify_password("", hashed) is False


class TestSessionTokens:
    """Tests for session token generation and hashing."""

    def test_token_length(self):
        token = generate_session_token()
        assert len(token) == 64  # 32 bytes = 64 hex chars

    def test_tokens_are_unique(self):
        tokens = {generate_session_token() for _ in range(100)}
        assert len(tokens) == 100

    def test_hash_token_deterministic(self):
        token = "abc123"
        h1 = hash_token(token)
        h2 = hash_token(token)
        assert h1 == h2

    def test_hash_token_different_inputs(self):
        assert hash_token("token_a") != hash_token("token_b")

    def test_csrf_token_is_bound_to_session(self):
        token = generate_session_token()
        csrf = generate_csrf_token(token)
        assert verify_csrf_token(token, csrf)
        assert not verify_csrf_token(generate_session_token(), csrf)


class TestExportSafety:
    def test_csv_formula_prefixes_are_neutralized(self):
        assert ReportService._csv_safe("=HYPERLINK('bad')").startswith("'")
        assert ReportService._csv_safe("+1+1").startswith("'")
        assert ReportService._csv_safe("ordinary text") == "ordinary text"
