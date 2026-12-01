"""
Integration tests for authentication API endpoints.

Tests login, logout, registration, session management, and rate limiting.
"""

from fastapi.testclient import TestClient

from tests.conftest import login_as


class TestLogin:
    """Tests for POST /api/v1/auth/login"""

    def test_login_success(self, client: TestClient, admin_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": admin_user.email,
                "password": "TestAdmin@123",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == admin_user.email
        assert data["roles"] == ["admin"]
        assert "traceline_session" in resp.cookies

    def test_login_wrong_password(self, client: TestClient, admin_user):
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": admin_user.email,
                "password": "WrongPassword@1",
            },
        )
        assert resp.status_code == 401
        assert "Invalid email or password" in resp.json()["detail"]

    def test_login_nonexistent_email(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": "nobody@example.com",
                "password": "SomePassword@1",
            },
        )
        assert resp.status_code == 401

    def test_login_inactive_user(self, client: TestClient, admin_user, db_session):
        admin_user.is_active = False
        db_session.commit()
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": admin_user.email,
                "password": "TestAdmin@123",
            },
        )
        assert resp.status_code == 401
        # Restore for cleanup
        admin_user.is_active = True
        db_session.commit()

    def test_login_short_password_rejected(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/login",
            json={
                "email": "test@test.com",
                "password": "short",
            },
        )
        assert resp.status_code == 422  # Validation error


class TestLogout:
    """Tests for POST /api/v1/auth/logout"""

    def test_logout_clears_session(self, client: TestClient, admin_user):
        login_as(client, admin_user.email, "TestAdmin@123")
        resp = client.post("/api/v1/auth/logout")
        assert resp.status_code == 204

        # Verify session is invalid
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_logout_without_session(self, client: TestClient):
        resp = client.post("/api/v1/auth/logout")
        assert resp.status_code == 204  # Should not error


class TestGetMe:
    """Tests for GET /api/v1/auth/me"""

    def test_get_me_authenticated(self, client: TestClient, admin_user):
        login_as(client, admin_user.email, "TestAdmin@123")
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        data = resp.json()
        assert data["user"]["email"] == admin_user.email
        assert "expires_at" in data

    def test_get_me_unauthenticated(self, client: TestClient):
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401


class TestRegistration:
    """Tests for POST /api/v1/auth/register"""

    def test_register_success(self, client: TestClient, db_session):
        import uuid

        email = f"newuser-{uuid.uuid4().hex[:6]}@example.com"
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "New User",
                "email": email,
                "password": "NewUser@12345",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == email
        assert data["is_active"] is True
        assert "viewer" in data["roles"]
        # Cleanup
        from sqlalchemy import text

        db_session.execute(
            text("DELETE FROM user_roles WHERE user_id = (SELECT id FROM users WHERE email = :e)"),
            {"e": email},
        )
        db_session.execute(text("DELETE FROM users WHERE email = :e"), {"e": email})
        db_session.commit()

    def test_register_duplicate_email(self, client: TestClient, admin_user):
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Duplicate",
                "email": admin_user.email,
                "password": "Duplicate@123",
            },
        )
        assert resp.status_code == 409
