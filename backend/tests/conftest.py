"""
Test fixtures shared across the backend test suite.

Uses a test-specific database with committed test data.
Each test class gets fresh data via setup that is cleaned up afterwards.
"""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

# Ensure we use test settings BEFORE importing app modules
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://traceline:traceline@localhost:5432/traceline_test"
)
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["ALLOW_REGISTRATION"] = "true"

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.db.models import Role, User, UserRole
from app.main import app

# ── Test database setup ──────────────────────────────────────────
TEST_DB_URL = os.environ["DATABASE_URL"]
test_engine = create_engine(TEST_DB_URL, echo=False)
TestSession = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create all tables in the test database once per test session."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    # Seed roles (required by all tests)
    db = TestSession()
    try:
        for role_data in [
            {"name": "admin", "description": "Admin"},
            {"name": "investigator", "description": "Investigator"},
            {"name": "reviewer", "description": "Reviewer"},
            {"name": "approver", "description": "Approver"},
            {"name": "viewer", "description": "Viewer"},
        ]:
            existing = db.query(Role).filter_by(name=role_data["name"]).first()
            if not existing:
                db.add(Role(**role_data))
        db.commit()
    finally:
        db.close()

    yield

    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session():
    """Provide a database session for each test. Cleans up test-created data after."""
    session = TestSession()
    yield session
    session.close()


@pytest.fixture
def client(db_session: Session):
    """
    FastAPI test client with DB dependency override.
    Uses the same test database session factory so auth service
    can read committed test data.
    """

    def _override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ── Helper to create test users ──────────────────────────────────


def _create_test_user(db: Session, role_name: str, prefix: str, password: str) -> User:
    """Create a test user with a specific role and commit to DB."""
    role = db.query(Role).filter_by(name=role_name).first()
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"
    user = User(
        full_name=f"Test {prefix.title()}",
        email=email,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def admin_user(db_session: Session) -> User:
    """Create and commit an admin user for testing."""
    user = _create_test_user(db_session, "admin", "admin", "TestAdmin@123")
    yield user
    # Cleanup: delete user and related data
    db_session.execute(text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(
        text("DELETE FROM case_memberships WHERE user_id = :uid"), {"uid": str(user.id)}
    )
    db_session.execute(text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": str(user.id)})
    db_session.commit()


@pytest.fixture
def investigator_user(db_session: Session) -> User:
    """Create and commit an investigator user for testing."""
    user = _create_test_user(db_session, "investigator", "investigator", "TestInvest@123")
    yield user
    db_session.execute(text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(
        text("DELETE FROM case_memberships WHERE user_id = :uid"), {"uid": str(user.id)}
    )
    db_session.execute(text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": str(user.id)})
    db_session.commit()


@pytest.fixture
def viewer_user(db_session: Session) -> User:
    """Create and commit a viewer user for testing."""
    user = _create_test_user(db_session, "viewer", "viewer", "TestViewer@123")
    yield user
    db_session.execute(text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(
        text("DELETE FROM case_memberships WHERE user_id = :uid"), {"uid": str(user.id)}
    )
    db_session.execute(text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": str(user.id)})
    db_session.commit()


@pytest.fixture
def reviewer_user(db_session: Session) -> User:
    """Create and commit a reviewer user for independent review tests."""
    user = _create_test_user(db_session, "reviewer", "reviewer", "TestReview@123")
    yield user
    db_session.execute(text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(
        text("DELETE FROM case_memberships WHERE user_id = :uid"), {"uid": str(user.id)}
    )
    db_session.execute(text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": str(user.id)})
    db_session.commit()


@pytest.fixture
def approver_user(db_session: Session) -> User:
    """Create and commit an approver user for final-decision tests."""
    user = _create_test_user(db_session, "approver", "approver", "TestApprove@123")
    yield user
    db_session.execute(text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(
        text("DELETE FROM case_memberships WHERE user_id = :uid"), {"uid": str(user.id)}
    )
    db_session.execute(text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": str(user.id)})
    db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": str(user.id)})
    db_session.commit()


def login_as(client: TestClient, email: str, password: str):
    """Helper to log in a user via the API."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.json()}"
    return resp
