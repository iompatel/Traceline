"""
Integration tests for case management API endpoints.

Tests case creation, listing, access control, and membership management.
"""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import login_as


class TestCaseCreation:
    """Tests for POST /api/v1/cases"""

    def test_admin_can_create_case(self, client: TestClient, admin_user, db_session):
        login_as(client, admin_user.email, "TestAdmin@123")
        case_num = f"TC-{uuid.uuid4().hex[:6]}"
        resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Test Case Alpha",
                "case_number": case_num,
                "description": "A test case for integration testing.",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Test Case Alpha"
        assert data["status"] == "open"
        assert data["member_count"] == 1  # Creator auto-added
        # Cleanup
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": data["id"]}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": data["id"]})
        db_session.commit()

    def test_investigator_can_create_case(self, client: TestClient, investigator_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_num = f"IC-{uuid.uuid4().hex[:6]}"
        resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Investigator Case",
                "case_number": case_num,
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        # Cleanup
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": data["id"]}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": data["id"]})
        db_session.commit()

    def test_viewer_cannot_create_case(self, client: TestClient, viewer_user):
        login_as(client, viewer_user.email, "TestViewer@123")
        resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Viewer Case",
                "case_number": "VC-001",
            },
        )
        assert resp.status_code == 403

    def test_duplicate_case_number_rejected(self, client: TestClient, admin_user, db_session):
        login_as(client, admin_user.email, "TestAdmin@123")
        case_num = f"DUP-{uuid.uuid4().hex[:6]}"
        resp1 = client.post(
            "/api/v1/cases",
            json={
                "title": "First Case",
                "case_number": case_num,
            },
        )
        assert resp1.status_code == 201
        resp2 = client.post(
            "/api/v1/cases",
            json={
                "title": "Duplicate Case",
                "case_number": case_num,
            },
        )
        assert resp2.status_code == 409
        # Cleanup
        data = resp1.json()
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": data["id"]}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": data["id"]})
        db_session.commit()


class TestCaseAccess:
    """Tests for case-level authorization."""

    def test_member_can_view_case(self, client: TestClient, admin_user, db_session):
        login_as(client, admin_user.email, "TestAdmin@123")
        case_num = f"AC-{uuid.uuid4().hex[:6]}"
        resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Accessible Case",
                "case_number": case_num,
            },
        )
        assert resp.status_code == 201
        case_id = resp.json()["id"]

        resp = client.get(f"/api/v1/cases/{case_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == case_id
        # Cleanup
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": case_id}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": case_id})
        db_session.commit()

    def test_non_member_cannot_view_case(
        self, client: TestClient, admin_user, viewer_user, db_session
    ):
        # Admin creates a case
        login_as(client, admin_user.email, "TestAdmin@123")
        case_num = f"RC-{uuid.uuid4().hex[:6]}"
        resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Restricted Case",
                "case_number": case_num,
            },
        )
        assert resp.status_code == 201
        case_id = resp.json()["id"]

        # Viewer tries to access (not a member)
        login_as(client, viewer_user.email, "TestViewer@123")
        resp = client.get(f"/api/v1/cases/{case_id}")
        assert resp.status_code == 403
        # Cleanup
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": case_id}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": case_id})
        db_session.commit()

    def test_unauthenticated_cannot_list_cases(self, client: TestClient):
        resp = client.get("/api/v1/cases")
        assert resp.status_code == 401
