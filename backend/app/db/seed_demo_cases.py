"""
Seed additional demonstration cases through the REAL API pipeline.

Unlike hand-faked fixtures, every case below is created live: an investigator
uploads real evidence files, the ingestion adapters + NLP pipeline genuinely
extract entities/events/temporal expressions, and the demo reviewer account
performs real review actions. This keeps the demo data honest — what the
examiner sees in the timeline is what the pipeline actually extracted.

Run while the backend is up (default http://localhost:8000):

    .venv/bin/python -m app.db.seed_demo_cases
"""

import sys
from pathlib import Path
from typing import Any

import httpx

BASE = "http://localhost:8000/api/v1"
SAMPLES = Path(__file__).resolve().parents[3] / "sample_data" / "synthetic"

INVESTIGATOR = ("investigator@traceline.demo", "Invest@12345")
REVIEWER = ("reviewer@traceline.demo", "Review@12345")

# Each case: number, title, description, evidence files, a manual event.
CASES: list[dict[str, Any]] = [
    {
        "case_number": "CASE-2024-FALCON",
        "title": "Operation Falcon — Corporate Embezzlement & Wire Fraud",
        "description": (
            "Suspicious wire transfers from Apex Financial Corp accounts to offshore "
            "destinations, authorized under a compromised employee profile."
        ),
        "files": ["financial_transfers.csv", "email_thread.eml"],
        "manual_event": {
            "description": "Compliance officer received the bank's third-party alert call and froze account ACC_100234.",
            "event_type": "incident",
            "occurred_at": "2024-10-19T11:05",
        },
    },
    {
        "case_number": "CASE-2024-NIGHTOWL",
        "title": "Operation Night Owl — Server Intrusion & Data Exfiltration",
        "description": (
            "Anomalous after-hours access to the Apex Financial secure gateway: "
            "447MB client dossier downloaded from a foreign IP and audit logs wiped."
        ),
        "files": ["server_access.log", "security_incident_report.pdf"],
        "manual_event": {
            "description": "SOC team isolated the gateway and reset all privileged credentials.",
            "event_type": "cyber_access",
            "occurred_at": "2024-11-03T07:30",
        },
    },
    {
        "case_number": "CASE-2024-LANTERN",
        "title": "Operation Lantern — Missing Person: Kavya Iyer",
        "description": (
            "27-year-old software engineer last seen leaving Taurus Tech Park on "
            "November 12, 2024; phone dormant since the following morning."
        ),
        "files": ["missing_person_report.txt", "witness_interview.txt"],
        "manual_event": {
            "description": "Family filed the formal missing person report at Whitefield police station.",
            "event_type": "general",
        },
    },
    {
        "case_number": "CASE-2024-HARBOR",
        "title": "Operation Harbor — Workplace Harassment Inquiry (POSH)",
        "description": (
            "Internal POSH committee inquiry into repeated misconduct allegations "
            "at the Meridian Logistics Warehouse B distribution center."
        ),
        "files": ["harassment_thread.eml", "hr_witness_statement.docx"],
        "manual_event": {
            "description": "POSH committee constituted; both witnesses agreed to depose.",
            "event_type": "general",
            "occurred_at": "2024-11-20T10:00",
        },
    },
    {
        "case_number": "CASE-2024-MARLOW",
        "title": "Operation Marlow — Insurance Claim Verification",
        "description": (
            "Cross-verification of a warehouse fire insurance claim with conflicting "
            "timeline statements from the claimant and the fire investigator."
        ),
        "files": ["investigation_report.txt"],
        "manual_event": None,
    },
]


def login(client: httpx.Client, email: str, password: str) -> None:
    resp = client.post(f"{BASE}/auth/login", json={"email": email, "password": password})
    resp.raise_for_status()
    client.headers["X-CSRF-Token"] = resp.json()["csrf_token"]


def seed() -> None:
    # Admin fetches demo user IDs so the investigator can grant case access.
    admin_client = httpx.Client(base_url=BASE, timeout=60.0)
    login(admin_client, "admin@traceline.demo", "Admin@12345")
    users = {u["email"]: u["id"] for u in admin_client.get("/users").json()["users"]}
    admin_client.close()
    reviewer_id = users.get("reviewer@traceline.demo")
    approver_id = users.get("approver@traceline.demo")
    viewer_id = users.get("viewer@traceline.demo")

    with httpx.Client(base_url=BASE, timeout=120.0) as client:
        login(client, *INVESTIGATOR)
        print("Signed in as demo investigator.")

        for case in CASES:
            existing = client.get("/cases").json().get("cases", [])
            existing_case = next(
                (item for item in existing if item["case_number"] == case["case_number"]),
                None,
            )
            if existing_case:
                case_id = existing_case["id"]
                current_members = {
                    item["user_id"] for item in client.get(f"/cases/{case_id}/members").json()
                }
                for uid, role in (
                    (reviewer_id, "reviewer"),
                    (approver_id, "approver"),
                    (viewer_id, "viewer"),
                ):
                    if uid and str(uid) not in current_members:
                        client.post(
                            f"/cases/{case_id}/members",
                            json={"user_id": str(uid), "membership_role": role},
                        ).raise_for_status()
                print(f"  {case['case_number']} already exists — team synchronized.")
                continue

            print(f"\nCreating {case['case_number']}: {case['title']}")
            resp = client.post(
                "/cases",
                json={
                    "title": case["title"],
                    "case_number": case["case_number"],
                    "description": case["description"],
                },
            )
            resp.raise_for_status()
            case_id = resp.json()["id"]

            # Grant the independent workflow roles access to this case.
            for uid, role in (
                (reviewer_id, "reviewer"),
                (approver_id, "approver"),
                (viewer_id, "viewer"),
            ):
                if uid:
                    client.post(
                        f"/cases/{case_id}/members",
                        json={
                            "user_id": str(uid),
                            "membership_role": role,
                        },
                    )

            for filename in case["files"]:
                path = SAMPLES / filename
                if not path.exists():
                    print(f"    ! missing file {filename} — skipped")
                    continue
                with open(path, "rb") as f:
                    up = client.post(
                        f"/cases/{case_id}/evidence",
                        files={"file": (filename, f)},
                    )
                up.raise_for_status()
                evidence_id = up.json()["id"]
                print(f"    uploaded {filename} (sha256 {up.json()['sha256'][:12]}…)")

                proc = client.post(f"/evidence/{evidence_id}/process")
                proc.raise_for_status()
                result = proc.json()
                print(
                    f"    NLP extracted {result['events_extracted']} events "
                    f"from {result['segments']} segments"
                )

            if case.get("manual_event"):
                me = client.post(f"/cases/{case_id}/events", json=case["manual_event"])
                me.raise_for_status()
                print("    manual event recorded")

        # Reviewer pass: accept the first pending event of each new case so the
        # demo shows a realistic mix of pending / accepted review states.
        print("\nReviewer pass over new cases…")
        with httpx.Client(base_url=BASE, timeout=60.0) as reviewer_client:
            login(reviewer_client, *REVIEWER)
            cases = reviewer_client.get("/cases").json().get("cases", [])
            for c in cases:
                if c["case_number"] not in {x["case_number"] for x in CASES}:
                    continue
                tl = reviewer_client.get(f"/cases/{c['id']}/events?review_status=pending").json()
                pending = tl["events"]
                if pending:
                    reviewer_client.post(
                        f"/events/{pending[0]['id']}/review",
                        json={"action": "accept", "comment": "Verified against source document."},
                    )
                    print(f"  {c['case_number']}: accepted '{pending[0]['description'][:48]}…'")

        print("\nApprover pass over reviewed events…")
        with httpx.Client(base_url=BASE, timeout=60.0) as approver_client:
            login(approver_client, "approver@traceline.demo", "Approve@12345")
            cases = approver_client.get("/cases").json().get("cases", [])
            for case in cases:
                if case["case_number"] not in {item["case_number"] for item in CASES}:
                    continue
                timeline = approver_client.get(
                    f"/cases/{case['id']}/events?approval_status=pending"
                ).json()
                for event in timeline["events"][:1]:
                    approver_client.post(
                        f"/events/{event['id']}/approval",
                        json={
                            "action": "approve",
                            "comment": "Final demo supervisor source check complete.",
                        },
                    ).raise_for_status()
                    print(f"  {case['case_number']}: approved '{event['description'][:48]}…'")

    print("\nDemo cases ready.")


if __name__ == "__main__":
    try:
        seed()
    except httpx.ConnectError:
        print("Backend unreachable — start it first:  .venv/bin/uvicorn app.main:app --port 8000")
        sys.exit(1)
