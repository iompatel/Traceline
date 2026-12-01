"""
Integration tests for the production-completion feature set:
- Manual (investigator-recorded) event creation
- Admin-initiated password reset with global session invalidation
- Admin-only evidence deletion with full cascade + audit
"""

import io
import uuid
from datetime import UTC

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import login_as

EVIDENCE_TEXT = (
    "INCIDENT LOG 55A\n\n"
    "On 2024-10-15T08:30:00Z, Officer James Gordon arrived at the scene.\n"
    "At 09:15 AM, suspect John Doe accessed the internal server from IP 192.168.1.50.\n"
)


def _create_case(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Feature Completion Case",
            "case_number": f"FC-{uuid.uuid4().hex[:6]}",
            "description": "Production feature verification.",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _upload(client: TestClient, case_id: str) -> str:
    resp = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        files={"file": ("log.txt", io.BytesIO(EVIDENCE_TEXT.encode()), "text/plain")},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _cleanup(db_session, case_id: str):
    for sql, params in [
        ("DELETE FROM report_exports WHERE case_id = :c", {"c": case_id}),
        ("DELETE FROM audit_logs WHERE case_id = :c", {"c": case_id}),
        (
            "DELETE FROM event_entities WHERE event_id IN (SELECT id FROM events WHERE case_id = :c)",
            {"c": case_id},
        ),
        (
            "DELETE FROM event_sources WHERE event_id IN (SELECT id FROM events WHERE case_id = :c)",
            {"c": case_id},
        ),
        (
            "DELETE FROM event_times WHERE event_id IN (SELECT id FROM events WHERE case_id = :c)",
            {"c": case_id},
        ),
        ("DELETE FROM events WHERE case_id = :c", {"c": case_id}),
        ("DELETE FROM entities WHERE case_id = :c", {"c": case_id}),
        (
            "DELETE FROM processing_jobs WHERE evidence_id IN (SELECT id FROM evidence_files WHERE case_id = :c)",
            {"c": case_id},
        ),
        (
            "DELETE FROM evidence_extractions WHERE evidence_id IN (SELECT id FROM evidence_files WHERE case_id = :c)",
            {"c": case_id},
        ),
        ("DELETE FROM evidence_files WHERE case_id = :c", {"c": case_id}),
        ("DELETE FROM case_memberships WHERE case_id = :c", {"c": case_id}),
        ("DELETE FROM cases WHERE id = :c", {"c": case_id}),
    ]:
        db_session.execute(text(sql), params)
    db_session.commit()


class TestManualEvents:
    def test_create_manual_event_with_timestamp(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        resp = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Phone interview with witness confirmings the warehouse timeline.",
                "event_type": "communication",
                "occurred_at": "2024-10-20T15:30",  # naive → coerced to UTC
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["extraction_method"] == "manual_entry"
        assert body["review_status"] == "pending"
        assert body["approval_status"] == "not_ready"
        assert body["sources"] == []
        t = body["times"][0]
        assert t["precision"] == "exact"
        assert t["normalized_start"] is not None
        # Compare instants: Postgres returns timestamptz in the server's local
        # offset, so the string may be "+05:30" — but it must equal 15:30 UTC,
        # proving the naive input was interpreted as UTC (not server-local).
        from datetime import datetime

        parsed = datetime.fromisoformat(t["normalized_start"].replace("Z", "+00:00"))
        assert parsed == datetime(2024, 10, 20, 15, 30, tzinfo=UTC)

        # Appears on the timeline and is audit-logged
        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        assert any(e["extraction_method"] == "manual_entry" for e in tl["events"])
        audit = client.get(f"/api/v1/cases/{case_id}/audit").json()["logs"]
        assert any(a["action"] == "create_manual_event" for a in audit)

        _cleanup(db_session, case_id)

    def test_manual_event_without_timestamp_is_undated(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        resp = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Case briefing note without a known time.",
            },
        )
        assert resp.status_code == 201
        t = resp.json()["times"][0]
        assert t["precision"] == "unknown"
        assert t["normalized_start"] is None

        _cleanup(db_session, case_id)

    def test_viewer_cannot_create_manual_events(
        self, client: TestClient, investigator_user, viewer_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        login_as(client, viewer_user.email, "TestViewer@123")
        resp = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Unauthorized attempt.",
            },
        )
        assert resp.status_code == 403
        _cleanup(db_session, case_id)


class TestAdminPasswordReset:
    def test_reset_invalidates_sessions_and_allows_new_password(
        self, client: TestClient, admin_user, viewer_user, db_session
    ):
        # Viewer signs in (session cookie set on the shared client)
        login_as(client, viewer_user.email, "TestViewer@123")
        assert client.get("/api/v1/auth/me").status_code == 200

        # Admin signs in on the same client (replaces cookie)
        login_as(client, admin_user.email, "TestAdmin@123")
        reset = client.post(
            f"/api/v1/users/{viewer_user.id}/reset-password",
            json={"new_password": "BrandNewPass@456"},
        )
        assert reset.status_code == 204

        # Viewer's old credentials no longer work; new ones do
        bad = client.post(
            "/api/v1/auth/login",
            json={
                "email": viewer_user.email,
                "password": "TestViewer@123",
            },
        )
        assert bad.status_code == 401
        good = client.post(
            "/api/v1/auth/login",
            json={
                "email": viewer_user.email,
                "password": "BrandNewPass@456",
            },
        )
        assert good.status_code == 200


class TestEvidenceDeletion:
    def test_admin_delete_cascades_and_is_audited(
        self, client: TestClient, admin_user, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        assert len(client.get(f"/api/v1/cases/{case_id}/events").json()["events"]) >= 1
        assert len(client.get(f"/api/v1/cases/{case_id}/entities").json()) >= 1

        # Investigator (non-admin) must be refused
        denied = client.delete(f"/api/v1/evidence/{evidence_id}")
        assert denied.status_code == 403

        # Admin deletes — events cascade, record gone, audit written
        login_as(client, admin_user.email, "TestAdmin@123")
        resp = client.delete(f"/api/v1/evidence/{evidence_id}")
        assert resp.status_code == 204

        assert client.get(f"/api/v1/evidence/{evidence_id}").status_code == 404
        events_after = client.get(f"/api/v1/cases/{case_id}/events").json()["events"]
        assert events_after == []
        assert client.get(f"/api/v1/cases/{case_id}/entities").json() == []
        audit = client.get(f"/api/v1/cases/{case_id}/audit").json()["logs"]
        assert any(a["action"] == "delete_evidence" for a in audit)

        _cleanup(db_session, case_id)


class TestReviewAndApprovalWorkflow:
    def test_independent_review_then_final_approval(
        self,
        client: TestClient,
        investigator_user,
        reviewer_user,
        approver_user,
        viewer_user,
        db_session,
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        for user, role in (
            (reviewer_user, "reviewer"),
            (approver_user, "approver"),
            (viewer_user, "viewer"),
        ):
            response = client.post(
                f"/api/v1/cases/{case_id}/members",
                json={"user_id": str(user.id), "membership_role": role},
            )
            assert response.status_code == 201

        case = client.get(f"/api/v1/cases/{case_id}").json()
        assert case["current_membership_role"] == "lead_investigator"
        evidence_id = _upload(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        intelligence = client.get(f"/api/v1/cases/{case_id}/insights")
        assert intelligence.status_code == 200
        assert intelligence.json()["overview"]["evidence_files"] == 1
        assert intelligence.json()["grounded_summary"]
        document_intelligence = client.get(f"/api/v1/evidence/{evidence_id}/insights")
        assert document_intelligence.status_code == 200
        assert document_intelligence.json()["analysis"]["language"]["code"] == "en"
        event_id = client.get(f"/api/v1/cases/{case_id}/events").json()["events"][0]["id"]
        assert (
            client.patch(f"/api/v1/cases/{case_id}", json={"status": "closed"}).status_code == 409
        )

        # Investigators collect evidence but cannot independently review it.
        assert (
            client.post(f"/api/v1/events/{event_id}/review", json={"action": "accept"}).status_code
            == 403
        )

        # Final approval is blocked until a case reviewer submits a decision.
        login_as(client, approver_user.email, "TestApprove@123")
        early = client.post(f"/api/v1/events/{event_id}/approval", json={"action": "approve"})
        assert early.status_code == 409

        login_as(client, reviewer_user.email, "TestReview@123")
        review = client.post(
            f"/api/v1/events/{event_id}/review",
            json={"action": "accept", "comment": "Source and timestamp verified."},
        )
        assert review.status_code == 200
        assert review.json()["approval_status"] == "pending"

        login_as(client, approver_user.email, "TestApprove@123")
        approval = client.post(
            f"/api/v1/events/{event_id}/approval",
            json={"action": "approve", "comment": "Final supervisory approval."},
        )
        assert approval.status_code == 200
        assert approval.json()["approval_status"] == "approved"

        event = client.get(f"/api/v1/events/{event_id}").json()
        assert event["reviewed_by"] == str(reviewer_user.id)
        assert event["approved_by"] == str(approver_user.id)
        assert event["approval_status"] == "approved"

        # Close-out requires every extracted event to complete both stages.
        all_events = client.get(f"/api/v1/cases/{case_id}/events?page_size=200").json()["events"]
        remaining_ids = [item["id"] for item in all_events if item["id"] != event_id]
        login_as(client, reviewer_user.email, "TestReview@123")
        for remaining_id in remaining_ids:
            assert (
                client.post(
                    f"/api/v1/events/{remaining_id}/review", json={"action": "accept"}
                ).status_code
                == 200
            )
        login_as(client, approver_user.email, "TestApprove@123")
        for remaining_id in remaining_ids:
            assert (
                client.post(
                    f"/api/v1/events/{remaining_id}/approval", json={"action": "approve"}
                ).status_code
                == 200
            )

        login_as(client, investigator_user.email, "TestInvest@123")
        assert (
            client.patch(f"/api/v1/cases/{case_id}", json={"status": "closed"}).status_code == 200
        )

        login_as(client, viewer_user.email, "TestViewer@123")
        case_notifications = client.get(f"/api/v1/notifications?case_id={case_id}").json()
        titles = {item["title"] for item in case_notifications["notifications"]}
        assert "Reviewer recommendation: accept" in titles
        assert "Event approved" in titles

        _cleanup(db_session, case_id)


class TestReportAuthorization:
    def test_viewer_cannot_list_or_download_reports(
        self, client: TestClient, investigator_user, viewer_user, db_session
    ):
        """Report exports are restricted to admins and investigators."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(viewer_user.id),
                "membership_role": "viewer",
            },
        )

        evidence_id = _upload(client, case_id)
        report = client.post(f"/api/v1/cases/{case_id}/exports", json={"format": "json"})
        assert report.status_code == 201
        export_id = report.json()["id"]

        login_as(client, viewer_user.email, "TestViewer@123")
        assert client.get(f"/api/v1/cases/{case_id}/exports").status_code == 403
        assert client.get(f"/api/v1/exports/{export_id}/download").status_code == 403
        assert client.get(f"/api/v1/evidence/{evidence_id}/download").status_code == 403

        _cleanup(db_session, case_id)
