"""
End-to-End Integration tests for Evidence Intake, Processing, Timeline, Review, and Reports.
"""

import io
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import login_as


class TestEvidenceAndTimelineLifecycle:
    """Complete vertical slice test from upload to timeline to report export."""

    def test_full_pipeline_flow(
        self,
        client: TestClient,
        investigator_user,
        reviewer_user,
        approver_user,
        viewer_user,
        db_session,
    ):
        # 1. Login as investigator
        login_as(client, investigator_user.email, "TestInvest@123")

        # 2. Create a Case
        case_resp = client.post(
            "/api/v1/cases",
            json={
                "title": "Operation Nightfall",
                "case_number": f"NF-{uuid.uuid4().hex[:6]}",
                "description": "Investigation into unauthorized system exfiltration.",
            },
        )
        assert case_resp.status_code == 201
        case_id = case_resp.json()["id"]
        for user, role in (
            (reviewer_user, "reviewer"),
            (approver_user, "approver"),
        ):
            assert (
                client.post(
                    f"/api/v1/cases/{case_id}/members",
                    json={"user_id": str(user.id), "membership_role": role},
                ).status_code
                == 201
            )

        # 3. Upload Evidence (synthetic incident log text file)
        evidence_content = (
            "INCIDENT REPORT - LOG 4901\n\n"
            "On 2024-10-15T08:30:00Z, Officer James Gordon arrived at the scene.\n"
            "At 09:15 AM EST, suspect John Doe accessed the internal server from IP 192.168.1.50.\n"
            "Around 10:00 AM, the suspect transferred $250,000 from Acme Bank to an offshore account.\n"
            "Later in October 2024, Det. Sarah Connor interviewed the financial manager.\n"
        )
        file_bytes = io.BytesIO(evidence_content.encode("utf-8"))

        upload_resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("incident_log.txt", file_bytes, "text/plain")},
        )
        assert upload_resp.status_code == 201
        evidence_data = upload_resp.json()
        evidence_id = evidence_data["id"]
        assert evidence_data["original_name"] == "incident_log.txt"
        assert len(evidence_data["sha256"]) == 64  # valid SHA-256 hex string

        # 4. Verify Integrity check
        integrity_resp = client.post(f"/api/v1/evidence/{evidence_id}/verify-integrity")
        assert integrity_resp.status_code == 200
        assert integrity_resp.json()["integrity_consistent"] is True

        # 5. Process Evidence through NLP Pipeline
        process_resp = client.post(f"/api/v1/evidence/{evidence_id}/process")
        assert process_resp.status_code == 200
        process_data = process_resp.json()
        assert process_data["status"] == "completed"
        assert process_data["events_extracted"] >= 3

        # 6. Query Timeline
        timeline_resp = client.get(f"/api/v1/cases/{case_id}/events")
        assert timeline_resp.status_code == 200
        timeline_data = timeline_resp.json()
        events = timeline_data["events"]
        assert len(events) >= 3

        # Verify chronological ordering
        dated_times = [
            e["times"][0]["normalized_start"]
            for e in events
            if e["times"] and e["times"][0]["normalized_start"]
        ]
        assert dated_times == sorted(dated_times)

        # 7. Check Source Grounding for an event
        first_event = events[0]
        event_id = first_event["id"]
        assert len(first_event["sources"]) >= 1
        source_quote = first_event["sources"][0]["source_quote"]
        assert source_quote in evidence_content

        # 8. Human Review: Accept the first event
        login_as(client, reviewer_user.email, "TestReview@123")
        review_resp = client.post(
            f"/api/v1/events/{event_id}/review",
            json={"action": "accept", "comment": "Verified against network timestamps."},
        )
        assert review_resp.status_code == 200
        assert review_resp.json()["review_status"] == "accepted"

        # 9. Human Review: Correct description on second event
        second_event = events[1]
        correct_resp = client.post(
            f"/api/v1/events/{second_event['id']}/review",
            json={
                "action": "correct",
                "corrected_description": "Suspect John Doe unauthorized server intrusion from IP 192.168.1.50",
                "comment": "Refined wording to clarify intrusion intent.",
            },
        )
        assert correct_resp.status_code == 200
        assert correct_resp.json()["review_status"] == "corrected"

        # 9b. Assigned supervisor gives the final approval.
        login_as(client, approver_user.email, "TestApprove@123")
        approval = client.post(
            f"/api/v1/events/{event_id}/approval",
            json={"action": "approve", "comment": "Final source check complete."},
        )
        assert approval.status_code == 200
        assert approval.json()["approval_status"] == "approved"

        # 10. Audit Trail Inspection
        audit_resp = client.get(f"/api/v1/cases/{case_id}/audit")
        assert audit_resp.status_code == 200
        audit_logs = audit_resp.json()["logs"]
        actions = [log["action"] for log in audit_logs]
        assert "upload_evidence" in actions
        assert "verify_integrity" in actions
        assert "process_evidence" in actions
        assert "review_event_accept" in actions
        assert "review_event_correct" in actions
        assert "approve_event_approve" in actions

        # 11. Generate PDF, CSV, and JSON Reports
        login_as(client, investigator_user.email, "TestInvest@123")
        for fmt in ["json", "csv", "pdf"]:
            report_resp = client.post(
                f"/api/v1/cases/{case_id}/exports",
                json={"format": fmt, "include_sources": True},
            )
            assert report_resp.status_code == 201
            export_data = report_resp.json()
            assert export_data["format"] == fmt
            assert export_data["report_hash"] is not None

            # Download report file
            dl_resp = client.get(f"/api/v1/exports/{export_data['id']}/download")
            assert dl_resp.status_code == 200
            assert len(dl_resp.content) > 0

        # 12. Security Authorization Test:
        # A different unassigned viewer must NOT be able to view this case's events or upload evidence
        login_as(client, viewer_user.email, "TestViewer@123")
        forbidden_resp = client.get(f"/api/v1/cases/{case_id}/events")
        assert forbidden_resp.status_code == 403

        # Cleanup test records
        db_session.execute(
            text("DELETE FROM report_exports WHERE case_id = :cid"), {"cid": case_id}
        )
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
        db_session.execute(
            text("DELETE FROM processing_jobs WHERE evidence_id = :eid"), {"eid": evidence_id}
        )
        db_session.execute(
            text("DELETE FROM evidence_extractions WHERE evidence_id = :eid"), {"eid": evidence_id}
        )
        db_session.execute(
            text("DELETE FROM evidence_files WHERE case_id = :cid"), {"cid": case_id}
        )
        db_session.execute(
            text("DELETE FROM case_memberships WHERE case_id = :cid"), {"cid": case_id}
        )
        db_session.execute(text("DELETE FROM cases WHERE id = :cid"), {"cid": case_id})
        db_session.commit()
