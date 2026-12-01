"""
Regression tests for production-readiness fixes:
- Role-based self-registration (investigator/reviewer/viewer; admin rejected)
- Background (async) evidence processing with live status polling
- Idempotent re-processing (no duplicate events)
- Timeline & report date filtering (naive UTC coercion + non-empty results)
- PDF rendering of evidence text containing XML-special characters
"""

import io
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import login_as

EVIDENCE_TEXT = (
    "INCIDENT LOG 77B\n\n"
    "On 2024-10-15T08:30:00Z, Officer James Gordon arrived at the scene.\n"
    "At 09:15 AM EST, suspect John Doe accessed the internal server from IP 192.168.1.50.\n"
    "The firewall log shows if a<b and b>c then drop. Around 10:00 AM, the suspect transferred $250,000.\n"
)


def _create_case(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Production Fixes Verification",
            "case_number": f"PF-{uuid.uuid4().hex[:6]}",
            "description": "Regression coverage for production fixes.",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _upload_evidence(client: TestClient, case_id: str) -> str:
    resp = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        files={"file": ("log_with_xml.txt", io.BytesIO(EVIDENCE_TEXT.encode()), "text/plain")},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def _cleanup(
    db_session, case_id: str, evidence_id: str | None = None, extra_user_id: str | None = None
):
    if extra_user_id:
        db_session.execute(
            text("DELETE FROM sessions WHERE user_id = :uid"), {"uid": extra_user_id}
        )
        db_session.execute(
            text("DELETE FROM user_roles WHERE user_id = :uid"), {"uid": extra_user_id}
        )
        db_session.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": extra_user_id})
    if evidence_id:
        db_session.execute(
            text("DELETE FROM processing_jobs WHERE evidence_id = :eid"), {"eid": evidence_id}
        )
        db_session.execute(
            text("DELETE FROM evidence_extractions WHERE evidence_id = :eid"), {"eid": evidence_id}
        )
    db_session.execute(text("DELETE FROM report_exports WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(text("DELETE FROM audit_logs WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(
        text(
            "DELETE FROM event_entities WHERE event_id IN (SELECT id FROM events WHERE case_id = :cid)"
        ),
        {"cid": case_id},
    )
    db_session.execute(
        text(
            "DELETE FROM event_sources WHERE event_id IN (SELECT id FROM events WHERE case_id = :cid)"
        ),
        {"cid": case_id},
    )
    db_session.execute(
        text(
            "DELETE FROM event_times WHERE event_id IN (SELECT id FROM events WHERE case_id = :cid)"
        ),
        {"cid": case_id},
    )
    db_session.execute(text("DELETE FROM events WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(text("DELETE FROM entities WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(text("DELETE FROM evidence_files WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": case_id})
    db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": case_id})
    db_session.commit()


class TestRoleRegistration:
    def test_register_with_reviewer_role(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Field Reviewer",
                "email": f"reg-rev-{uuid.uuid4().hex[:8]}@example.com",
                "password": "SecurePass@123",
                "role": "reviewer",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["roles"] == ["reviewer"]

    def test_register_rejects_privileged_roles(self, client: TestClient):
        # Investigator (case/evidence CRUD) and admin (user management)
        # accounts are invite-only — self-registration must refuse them.
        for role in ("admin", "investigator", "approver"):
            resp = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Escalation Attempt",
                    "email": f"reg-esc-{uuid.uuid4().hex[:8]}@example.com",
                    "password": "SecurePass@123",
                    "role": role,
                },
            )
            assert resp.status_code == 422

    def test_register_defaults_to_viewer(self, client: TestClient):
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Default Viewer",
                "email": f"reg-vew-{uuid.uuid4().hex[:8]}@example.com",
                "password": "SecurePass@123",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["roles"] == ["viewer"]


class TestAsyncProcessingAndIdempotency:
    def test_async_process_returns_202_and_completes(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)

        # Real-time mode: queue and return immediately
        resp = client.post(f"/api/v1/evidence/{evidence_id}/process?async=true")
        assert resp.status_code == 202
        assert resp.json()["status"] == "processing"

        # Background task runs to completion within the test client call cycle
        status_resp = client.get(f"/api/v1/evidence/{evidence_id}/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["ingestion_status"] == "completed"

        tl = client.get(f"/api/v1/cases/{case_id}/events").json()
        first_count = len(tl["events"])
        assert first_count >= 3

        # Re-processing (synchronous path) must not duplicate events
        reprocess = client.post(f"/api/v1/evidence/{evidence_id}/process")
        assert reprocess.status_code == 200
        tl2 = client.get(f"/api/v1/cases/{case_id}/events").json()
        assert len(tl2["events"]) == first_count

        _cleanup(db_session, case_id, evidence_id)

    def test_duplicate_process_while_running_conflicts(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)

        # Set evidence into processing state directly to simulate an active job
        db_session.execute(
            text("UPDATE evidence_files SET ingestion_status = 'processing' WHERE id = :eid"),
            {"eid": evidence_id},
        )
        db_session.commit()

        resp = client.post(f"/api/v1/evidence/{evidence_id}/process?async=true")
        assert resp.status_code == 409

        db_session.execute(
            text("UPDATE evidence_files SET ingestion_status = 'pending' WHERE id = :eid"),
            {"eid": evidence_id},
        )
        db_session.commit()
        _cleanup(db_session, case_id, evidence_id)

    def test_reprocessing_cannot_erase_human_review(
        self, client: TestClient, investigator_user, reviewer_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        assert (
            client.post(
                f"/api/v1/cases/{case_id}/members",
                json={"user_id": str(reviewer_user.id), "membership_role": "reviewer"},
            ).status_code
            == 201
        )
        evidence_id = _upload_evidence(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        event_id = client.get(f"/api/v1/cases/{case_id}/events").json()["events"][0]["id"]
        login_as(client, reviewer_user.email, "TestReview@123")
        assert (
            client.post(f"/api/v1/events/{event_id}/review", json={"action": "accept"}).status_code
            == 200
        )
        login_as(client, investigator_user.email, "TestInvest@123")
        blocked = client.post(f"/api/v1/evidence/{evidence_id}/process")
        assert blocked.status_code == 409
        assert "human review" in blocked.json()["detail"]

        _cleanup(db_session, case_id, evidence_id)


class TestDateFilterFixes:
    def test_timeline_naive_date_filter_does_not_crash(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        # Naive boundary (no timezone offset) must be coerced to UTC, not raise 500.
        # Only events with resolvable dates fall inside a window; undated and
        # reference-less times are preserved only in unfiltered views.
        unfiltered = client.get(f"/api/v1/cases/{case_id}/events")
        assert unfiltered.status_code == 200
        assert len(unfiltered.json()["events"]) >= 3

        resp = client.get(f"/api/v1/cases/{case_id}/events?date_from=2024-01-01&date_to=2025-01-01")
        assert resp.status_code == 200
        assert len(resp.json()["events"]) >= 1

        # Out-of-range window yields zero events
        empty = client.get(
            f"/api/v1/cases/{case_id}/events?date_from=2030-01-01&date_to=2031-01-01"
        )
        assert empty.status_code == 200
        assert len(empty.json()["events"]) == 0

        _cleanup(db_session, case_id, evidence_id)

    def test_report_with_date_filter_includes_events(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        # CSV with a matching date window must contain dated event rows
        # (the old code produced an always-empty report when filtering)
        report = client.post(
            f"/api/v1/cases/{case_id}/exports",
            json={
                "format": "csv",
                "include_sources": True,
                "date_from": "2024-01-01T00:00:00Z",
                "date_to": "2025-01-01T00:00:00Z",
            },
        )
        assert report.status_code == 201
        dl = client.get(f"/api/v1/exports/{report.json()['id']}/download")
        assert dl.status_code == 200
        assert dl.text.count("\n") >= 2  # header + at least the ISO-dated event row

        _cleanup(db_session, case_id, evidence_id)


class TestPdfXmlEscaping:
    def test_pdf_report_with_xml_special_characters_succeeds(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)  # text contains "a<b and b>c"
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        report = client.post(
            f"/api/v1/cases/{case_id}/exports",
            json={"format": "pdf", "include_sources": True},
        )
        assert report.status_code == 201
        dl = client.get(f"/api/v1/exports/{report.json()['id']}/download")
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "application/pdf"
        assert len(dl.content) > 1000

        _cleanup(db_session, case_id, evidence_id)


class TestExtractionReplacement:
    def test_repeated_entity_in_one_sentence_processes_cleanly(
        self, client: TestClient, investigator_user, db_session
    ):
        """The same entity appearing twice in one sentence (common in CSV rows)
        must be linked once, not twice — duplicate links violated the
        event_entities primary key and 500'd the whole pipeline."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        text = (
            "On 2024-10-15T09:00:00Z, Marcus Vance moved funds from ACC_100234 "
            "to ACC_8849201, and ACC_100234 was flagged again by ACC_100234 monitoring."
        )
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("repeat.txt", io.BytesIO(text.encode()), "text/plain")},
        )
        assert resp.status_code == 201
        evidence_id = resp.json()["id"]

        proc = client.post(f"/api/v1/evidence/{evidence_id}/process")
        assert proc.status_code == 200
        assert proc.json()["status"] == "completed"

        _cleanup(db_session, case_id, evidence_id)

    def test_view_text_works_after_reprocessing(
        self, client: TestClient, investigator_user, db_session
    ):
        """Re-processing creates a fresh extraction row; 'View Text' must never
        raise MultipleResultsFound (was a 500 before the fix)."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        evidence_id = _upload_evidence(client, case_id)

        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200

        text_resp = client.get(f"/api/v1/evidence/{evidence_id}/text")
        assert text_resp.status_code == 200
        assert "INCIDENT LOG" in text_resp.json()["raw_text"]

        # Search must not return duplicated hits from stacked extractions
        search = client.get(f"/api/v1/cases/{case_id}/search?q=Gordon")
        assert search.status_code == 200
        hits = search.json()["results"]
        offsets = {(h["start_offset"], h["end_offset"]) for h in hits}
        assert len(offsets) == len(hits)

        _cleanup(db_session, case_id, evidence_id)


class TestUploadAllowlist:
    def test_image_upload_rejected(self, client: TestClient, investigator_user, db_session):
        """No OCR adapter exists — images must be rejected at intake, not
        silently ingested as garbage text."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("photo.png", io.BytesIO(png_bytes), "image/png")},
        )
        assert resp.status_code == 400
        _cleanup(db_session, case_id)

    def test_eml_uploaded_as_text_plain_still_parsed_as_email(
        self, client: TestClient, investigator_user, db_session
    ):
        """Browsers upload .eml with text/plain media type — the email adapter
        must be selected by extension, preserving header segmentation."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)

        eml_content = (
            "Date: Tue, 15 Oct 2024 10:00:00 +0000\r\n"
            "From: insider@apex-financial.example\r\n"
            "To: handler@outside.example\r\n"
            "Subject: Wire Transfer Confirmation\r\n"
            "Message-ID: <wire-88410@apex-financial.example>\r\n"
            "\r\n"
            "The transfer of $50,000 was executed on 2024-10-15T10:00:00Z from IP 10.0.4.12.\r\n"
        )
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": ("wire_confirmation.eml", io.BytesIO(eml_content.encode()), "text/plain")
            },
        )
        assert resp.status_code == 201
        evidence_id = resp.json()["id"]

        assert client.post(f"/api/v1/evidence/{evidence_id}/process").status_code == 200
        text_resp = client.get(f"/api/v1/evidence/{evidence_id}/text")
        assert text_resp.status_code == 200
        raw = text_resp.json()["raw_text"]
        assert "Subject: Wire Transfer Confirmation" in raw
        assert "Message-ID" in raw

        _cleanup(db_session, case_id, evidence_id)


class TestNlpAuthGating:
    def test_analyze_requires_authentication(self, client: TestClient):
        resp = client.post(
            "/api/v1/nlp/analyze", json={"text": "On 2024-10-15, the suspect called Dr. Vance."}
        )
        assert resp.status_code == 401
