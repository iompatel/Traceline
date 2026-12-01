"""
Integration tests for admin CRUD completion + notification system + stats.
"""

import io
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from tests.conftest import login_as

EVIDENCE_TEXT = (
    "ADMIN FEATURES LOG\n\n"
    "On 2024-10-15T08:30:00Z, Officer James Gordon arrived at the scene.\n"
    "At 09:15 AM, suspect John Doe accessed the internal server from IP 192.168.1.50.\n"
)


def _create_case(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Admin Features Case",
            "case_number": f"AF-{uuid.uuid4().hex[:6]}",
            "description": "Admin CRUD + notifications verification.",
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


class TestAdminBroadcast:
    def test_broadcast_to_all_and_case_scope(
        self, client: TestClient, admin_user, investigator_user, viewer_user, db_session
    ):
        login_as(client, admin_user.email, "TestAdmin@123")
        resp = client.post(
            "/api/v1/notifications/send",
            json={
                "title": "Maintenance window",
                "message": "The system will be briefly unavailable tonight.",
                "type": "warning",
            },
        )
        assert resp.status_code == 201
        # all users except the admin sender
        assert resp.json()["sent"] == 2  # investigator + viewer fixtures

        login_as(client, viewer_user.email, "TestViewer@123")
        notifs = client.get("/api/v1/notifications").json()
        assert any(n["title"] == "Maintenance window" for n in notifs["notifications"])

        # non-admin cannot broadcast
        denied = client.post("/api/v1/notifications/send", json={"title": "x", "message": "y"})
        assert denied.status_code == 403
        _clear_notifications(db_session, [admin_user.id, investigator_user.id, viewer_user.id])

    def test_case_update_notifies_members(
        self, client: TestClient, investigator_user, viewer_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(viewer_user.id),
                "membership_role": "viewer",
            },
        )
        assert (
            client.patch(f"/api/v1/cases/{case_id}", json={"description": "Updated."}).status_code
            == 200
        )

        login_as(client, viewer_user.email, "TestViewer@123")
        titles = [n["title"] for n in client.get("/api/v1/notifications").json()["notifications"]]
        assert "Case updated" in titles

        _cleanup_case(db_session, case_id)
        _clear_notifications(db_session, [investigator_user.id, viewer_user.id])


def _clear_notifications(db_session, user_ids):
    from sqlalchemy import text as sql_text

    for uid in user_ids:
        db_session.execute(
            sql_text("DELETE FROM notifications WHERE user_id = :u"), {"u": str(uid)}
        )
    db_session.commit()


class TestNotifications:
    def test_processing_notifies_members(
        self, client: TestClient, investigator_user, viewer_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        # viewer is not a member → no notification for them
        evidence_id = _upload(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        # Investigator is the sole member & actor → no self-notification
        inv_notifs = client.get("/api/v1/notifications").json()
        assert inv_notifs["unread_count"] == 0

        # Grant viewer membership → viewer gets an access notification
        viewer_id = str(viewer_user.id)
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": viewer_id,
                "membership_role": "viewer",
            },
        )
        client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Manual event to fan out a notification.",
            },
        )
        # Re-process so the viewer (now a member) receives a processing notification
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        login_as(client, viewer_user.email, "TestViewer@123")
        notifs = client.get("/api/v1/notifications").json()
        titles = [n["title"] for n in notifs["notifications"]]
        assert "Case access granted" in titles
        assert "Manual event recorded" in titles
        assert "Evidence processed" in titles
        assert notifs["unread_count"] >= 3

        # Mark one read, then all read
        first_id = notifs["notifications"][0]["id"]
        assert client.post(f"/api/v1/notifications/{first_id}/read").status_code == 204
        read_all = client.post("/api/v1/notifications/read-all")
        assert read_all.status_code == 200
        assert read_all.json()["marked_read"] >= 1
        assert client.get("/api/v1/notifications").json()["unread_count"] == 0

        _cleanup_case(db_session, case_id)

    def test_review_notifies_other_members(
        self, client: TestClient, investigator_user, reviewer_user, viewer_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(viewer_user.id),
                "membership_role": "viewer",
            },
        )
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(reviewer_user.id),
                "membership_role": "reviewer",
            },
        )

        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        login_as(client, reviewer_user.email, "TestReview@123")
        assert (
            client.post(
                f"/api/v1/events/{tl['events'][0]['id']}/review",
                json={"action": "accept", "comment": "ok"},
            ).status_code
            == 200
        )

        login_as(client, viewer_user.email, "TestViewer@123")
        titles = [n["title"] for n in client.get("/api/v1/notifications").json()["notifications"]]
        assert "Reviewer recommendation: accept" in titles

        _cleanup_case(db_session, case_id)


class TestAdminStats:
    def test_stats_shape(self, client: TestClient, admin_user):
        login_as(client, admin_user.email, "TestAdmin@123")
        resp = client.get("/api/v1/admin/stats")
        assert resp.status_code == 200
        data = resp.json()
        for key in (
            "users",
            "cases",
            "evidence",
            "events",
            "entities",
            "reports",
            "recent_activity",
        ):
            assert key in data
        assert data["users"]["total"] >= 1
        assert isinstance(data["recent_activity"], list)

    def test_stats_forbidden_for_investigator(self, client: TestClient, investigator_user):
        login_as(client, investigator_user.email, "TestInvest@123")
        assert client.get("/api/v1/admin/stats").status_code == 403


class TestAdminCrud:
    def test_event_delete_admin_only_with_cascade(
        self, client: TestClient, admin_user, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        ev = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Event destined for deletion.",
            },
        ).json()

        # Investigator (non-admin) forbidden
        assert client.delete(f"/api/v1/events/{ev['id']}").status_code == 403

        login_as(client, admin_user.email, "TestAdmin@123")
        assert client.delete(f"/api/v1/events/{ev['id']}").status_code == 204
        assert client.get(f"/api/v1/events/{ev['id']}").status_code == 404
        audit = client.get(f"/api/v1/cases/{case_id}/audit").json()["logs"]
        assert any(a["action"] == "delete_event" for a in audit)

        _cleanup_case(db_session, case_id)

    def test_case_delete_cascades_everything(
        self, client: TestClient, admin_user, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        assert (
            client.post(f"/api/v1/cases/{case_id}/exports", json={"format": "json"}).status_code
            == 201
        )
        from app.core.config import settings
        from app.db.models import EvidenceFile, ReportExport

        evidence_row = db_session.get(EvidenceFile, evidence_id)
        report_row = db_session.execute(
            select(ReportExport).where(ReportExport.case_id == case_id)
        ).scalar_one()
        evidence_path = settings.evidence_storage_path / evidence_row.storage_key
        report_path = settings.exports_storage_path / report_row.storage_key
        assert evidence_path.exists() and report_path.exists()

        login_as(client, admin_user.email, "TestAdmin@123")
        assert client.delete(f"/api/v1/cases/{case_id}").status_code == 204
        assert client.get(f"/api/v1/cases/{case_id}").status_code == 404
        # Children are gone — admin bypasses access checks, so the events
        # endpoint answers 200 with an empty list rather than 404.
        events_resp = client.get(f"/api/v1/cases/{case_id}/events")
        assert events_resp.status_code == 200
        assert events_resp.json()["events"] == []
        assert client.get(f"/api/v1/evidence/{evidence_id}").status_code == 404
        assert not evidence_path.exists()
        assert not report_path.exists()

    def test_user_delete_guards(
        self, client: TestClient, admin_user, investigator_user, db_session
    ):
        # Investigator owns a created case → FK-protected
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        login_as(client, admin_user.email, "TestAdmin@123")
        # self-deletion blocked
        assert client.delete(f"/api/v1/users/{admin_user.id}").status_code == 400
        # case owner protected → 409 with guidance to deactivate instead
        assert client.delete(f"/api/v1/users/{investigator_user.id}").status_code == 409

        _cleanup_case(db_session, case_id)

    def test_investigator_cannot_delete_user_or_case(
        self, client: TestClient, investigator_user, admin_user
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        assert client.delete(f"/api/v1/users/{admin_user.id}").status_code == 403
        assert (
            client.delete("/api/v1/cases/00000000-0000-0000-0000-000000000000").status_code == 403
        )


def _cleanup_case(db_session, case_id: str):
    for sql, params in [
        ("DELETE FROM notifications WHERE case_id = :c", {"c": case_id}),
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
