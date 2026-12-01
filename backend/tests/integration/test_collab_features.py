"""
Tests for the collaborative-analysis feature set (Timesketch-style):
event starring, event comments, timeline histogram, and duplicate
SHA-256 evidence detection.
"""

import io
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import login_as

EVIDENCE_TEXT = (
    "COLLAB LOG\n\n"
    "On 2024-10-15T08:30:00Z, Officer James Gordon arrived at the scene.\n"
    "On 2024-10-16T09:00:00Z, suspect John Doe called the handler.\n"
    "Later in October 2024, a second meeting was observed.\n"
)


def _create_case(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Collaboration Features Case",
            "case_number": f"CL-{uuid.uuid4().hex[:6]}",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _cleanup(db_session, case_id: str):
    for sql, params in [
        (
            "DELETE FROM event_stars WHERE event_id IN (SELECT id FROM events WHERE case_id = :c)",
            {"c": case_id},
        ),
        (
            "DELETE FROM event_comments WHERE event_id IN (SELECT id FROM events WHERE case_id = :c)",
            {"c": case_id},
        ),
        ("DELETE FROM notifications WHERE case_id = :c", {"c": case_id}),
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


class TestEventStars:
    def test_star_toggle_and_filter(self, client: TestClient, investigator_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        ev = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Key finding candidate event.",
            },
        ).json()

        # star → timeline shows starred + starred_only filter works
        assert client.post(f"/api/v1/events/{ev['id']}/star").json()["starred"] is True
        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        assert tl["events"][0]["starred"] is True
        only = client.get(f"/api/v1/cases/{case_id}/events?starred_only=true").json()
        assert len(only["events"]) == 1

        # unstar → filter empties
        assert client.post(f"/api/v1/events/{ev['id']}/star").json()["starred"] is False
        empty = client.get(f"/api/v1/cases/{case_id}/events?starred_only=true").json()
        assert empty["events"] == []

        _cleanup(db_session, case_id)

    def test_star_is_per_user(self, client: TestClient, investigator_user, viewer_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(viewer_user.id),
                "membership_role": "viewer",
            },
        )
        ev = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Per-user star visibility probe.",
            },
        ).json()
        client.post(f"/api/v1/events/{ev['id']}/star")

        login_as(client, viewer_user.email, "TestViewer@123")
        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        assert tl["events"][0]["starred"] is False  # star belongs to the investigator
        assert client.post(f"/api/v1/events/{ev['id']}/star").status_code == 403

        _cleanup(db_session, case_id)


class TestEventComments:
    def test_comment_thread_roundtrip(
        self, client: TestClient, investigator_user, admin_user, viewer_user, db_session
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
        ev = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Comment thread probe event.",
            },
        ).json()

        # empty → add two comments from two users → ordered list + count on timeline
        assert client.get(f"/api/v1/events/{ev['id']}/comments").json() == []

        first = client.post(
            f"/api/v1/events/{ev['id']}/comments",
            json={"body": "Cross-check this against the bank log."},
        )
        assert first.status_code == 201
        assert first.json()["author"] == "Test Investigator"

        # invalid body rejected for an authorized commenter
        assert (
            client.post(f"/api/v1/events/{ev['id']}/comments", json={"body": ""}).status_code == 422
        )

        login_as(client, admin_user.email, "TestAdmin@123")
        second = client.post(
            f"/api/v1/events/{ev['id']}/comments",
            json={"body": "Page 4 contradicts the time here."},
        )
        assert second.status_code == 201
        assert second.json()["author"] == "Test Admin"

        # Viewer is read-only: can read the thread but cannot post to it.
        login_as(client, viewer_user.email, "TestViewer@123")
        denied = client.post(
            f"/api/v1/events/{ev['id']}/comments",
            json={"body": "Viewer should not be able to post this."},
        )
        assert denied.status_code == 403

        comments = client.get(f"/api/v1/events/{ev['id']}/comments").json()
        assert len(comments) == 2
        assert comments[0]["body"].startswith("Cross-check")

        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        assert tl["events"][0]["comment_count"] == 2

        _cleanup(db_session, case_id)


class TestHistogram:
    def test_day_and_month_buckets(self, client: TestClient, investigator_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        up = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("log.txt", io.BytesIO(EVIDENCE_TEXT.encode()), "text/plain")},
        )
        assert client.post(f"/api/v1/evidence/{up.json()['id']}/process").status_code == 200

        hist = client.get(f"/api/v1/cases/{case_id}/histogram").json()
        assert hist["bucket"] == "day"
        dated = sum(b["count"] for b in hist["buckets"])
        assert dated >= 2
        assert hist["total"] == dated + hist["undated"]

        months = client.get(f"/api/v1/cases/{case_id}/histogram?bucket=month").json()
        assert months["buckets"][0]["key"] == "2024-10"

        _cleanup(db_session, case_id)


class TestDuplicateEvidenceDetection:
    def test_same_sha256_rejected_with_409(self, client: TestClient, investigator_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        first = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": ("original.txt", io.BytesIO(b"identical forensic payload"), "text/plain")
            },
        )
        assert first.status_code == 201

        # same bytes, different filename → 409 duplicate
        dup = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": (
                    "renamed-copy.txt",
                    io.BytesIO(b"identical forensic payload"),
                    "text/plain",
                )
            },
        )
        assert dup.status_code == 409
        assert "SHA-256" in dup.json()["detail"]

        # different bytes → accepted
        other = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": ("different.txt", io.BytesIO(b"a different file entirely"), "text/plain")
            },
        )
        assert other.status_code == 201

        _cleanup(db_session, case_id)
