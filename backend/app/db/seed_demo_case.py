"""
Seed Preloaded Demonstration Case: Operation Aegis.

Generates a realistic forensic scenario with:
- Multiple multi-format digital evidence files (TXT, EML, PDF, CSV)
- Real SHA-256 consistency digests
- Chronological timeline events across all precision levels (exact, approximate, partial, range, undated)
- Candidate contradiction detection (conflicting statements between suspect and witness)
- Pre-existing review actions and append-only audit trail
- Access granted to all demo user roles (Admin, Investigator, Reviewer, Viewer)
"""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import shutil
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.db.models import (
    AuditLog,
    Case,
    CaseMembership,
    CaseStatus,
    Entity,
    Event,
    EventEntity,
    EventSource,
    EventTime,
    EvidenceExtraction,
    EvidenceFile,
    IngestionStatus,
    JobStatus,
    ProcessingJob,
    ReportExport,
    ReviewStatus,
    Role,
    TemporalPrecision,
    User,
)


def seed_demo_case():
    db: Session = SessionLocal()
    try:
        print("🔍 Checking for existing Operation Aegis demo case...")
        existing_case = db.execute(
            select(Case).where(Case.case_number == "CASE-2024-AEGIS")
        ).scalar_one_or_none()

        if existing_case:
            print("  Operation Aegis case already exists. Skipping recreation.")
            return

        # 1. Fetch demo users
        admin = db.execute(select(User).where(User.email == "admin@traceline.demo")).scalar_one()
        investigator = db.execute(select(User).where(User.email == "investigator@traceline.demo")).scalar_one()
        reviewer = db.execute(select(User).where(User.email == "reviewer@traceline.demo")).scalar_one()
        viewer = db.execute(select(User).where(User.email == "viewer@traceline.demo")).scalar_one()

        # 2. Create Case Dossier
        print("📁 Creating case: Operation Aegis — Corporate Espionage & Wire Transfer Fraud...")
        case_id = uuid.uuid4()
        case = Case(
            id=case_id,
            title="Operation Aegis — Corporate Espionage & Wire Transfer Fraud",
            case_number="CASE-2024-AEGIS",
            description=(
                "Multi-agency investigation into unauthorized intrusion at Apex Financial Corp, "
                "data exfiltration of confidential client dossiers, and suspicious wire transfers "
                "to offshore accounts at Zurich Capital Bank."
            ),
            status=CaseStatus.open,
            created_by=investigator.id,
        )
        db.add(case)
        db.flush()

        # 3. Grant Memberships to all demo accounts
        for u, role_name in [
            (investigator, "investigator"),
            (reviewer, "reviewer"),
            (admin, "investigator"),
            (viewer, "viewer"),
        ]:
            db.add(
                CaseMembership(
                    case_id=case.id,
                    user_id=u.id,
                    membership_role=role_name,
                    granted_by=admin.id,
                )
            )
        db.flush()

        # 4. Copy and Ingest Evidence Files
        evidence_storage_dir = settings.evidence_storage_path
        evidence_storage_dir.mkdir(parents=True, exist_ok=True)
        synthetic_dir = Path(__file__).resolve().parents[3] / "sample_data" / "synthetic"

        files_meta = [
            ("investigation_report.txt", "text/plain"),
            ("email_thread.eml", "message/rfc822"),
            ("security_incident_report.pdf", "application/pdf"),
            ("financial_transfers.csv", "text/csv"),
        ]

        evidence_records: dict[str, EvidenceFile] = {}

        for fname, mtype in files_meta:
            src = synthetic_dir / fname
            if not src.exists():
                continue

            content = src.read_bytes()
            sha256_hash = hashlib.sha256(content).hexdigest()
            storage_key = f"{uuid.uuid4()}_{fname}"
            dest = evidence_storage_dir / storage_key
            dest.write_bytes(content)

            ev = EvidenceFile(
                id=uuid.uuid4(),
                case_id=case.id,
                original_name=fname,
                storage_key=storage_key,
                sha256=sha256_hash,
                media_type=mtype,
                size_bytes=len(content),
                ingestion_status=IngestionStatus.completed,
                uploaded_by=investigator.id,
            )
            db.add(ev)
            db.flush()
            evidence_records[fname] = ev

            # Extraction text
            text_content = content.decode("utf-8", errors="replace")
            db.add(
                EvidenceExtraction(
                    evidence_id=ev.id,
                    extraction_version="1.0",
                    processor_version="1.0.0",
                    raw_text=text_content,
                    extraction_status="completed",
                )
            )

        print(f"  Ingested {len(evidence_records)} evidence documents with SHA-256 digests.")

        # 5. Seed Entities
        entities_data = [
            ("PERSON", "Marcus Vance", {"role": "Suspect / Former COO"}),
            ("PERSON", "John Miller", {"role": "Special Agent"}),
            ("PERSON", "Sarah Connor", {"role": "Detective / Investigator"}),
            ("PERSON", "Alice Smith", {"role": "Director of Security"}),
            ("PERSON", "David Chen", {"role": "System Administrator"}),
            ("PERSON", "Elena Rostova", {"role": "Foreign Associate"}),
            ("ORGANIZATION", "Apex Financial Corp", {"industry": "Financial Services"}),
            ("ORGANIZATION", "Zurich Capital Bank", {"industry": "Banking"}),
            ("ORGANIZATION", "Initech Holdings", {"industry": "Shell Entity"}),
            ("IDENTIFIER", "198.51.100.42", {"type": "IPv4 Address"}),
            ("IDENTIFIER", "TX_99214A", {"type": "Wire Transaction ID"}),
            ("LOCATION", "Geneva", {"country": "Switzerland"}),
        ]

        entity_models: dict[str, Entity] = {}
        for etype, label, meta in entities_data:
            ent = Entity(
                id=uuid.uuid4(),
                case_id=case.id,
                entity_type=etype,
                canonical_label=label,
                metadata_=meta,
            )
            db.add(ent)
            db.flush()
            entity_models[label] = ent

        # 6. Seed Chronological Events (Exact, Approximate, Partial, Range, Undated, and Contradictory)
        ev_report = evidence_records.get("investigation_report.txt")
        ev_email = evidence_records.get("email_thread.eml")
        ev_pdf = evidence_records.get("security_incident_report.pdf")

        events_manifest = [
            {
                "event_type": "cyber_access",
                "description": "Gateway intrusion sensor detected unauthorized brute-force login attempts from IP 198.51.100.42",
                "time_expr": "2024-10-14T23:45:00Z",
                "start": datetime(2024, 10, 14, 23, 45, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 14, 23, 45, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "On 2024-10-14T23:45:00Z, the intrusion detection sensor at Apex Financial Corp flagged unauthorized remote login attempts originating from IP address 198.51.100.42.",
                "evidence": ev_report,
                "review": ReviewStatus.accepted,
                "entities": ["Apex Financial Corp", "198.51.100.42"],
            },
            {
                "event_type": "meeting",
                "description": "Special Agent John Miller convened with Director Alice Smith at datacenter facility",
                "time_expr": "October 15, 2024 at 08:30 AM EST",
                "start": datetime(2024, 10, 15, 12, 30, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 12, 30, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "Special Agent John Miller arrived at the corporate datacenter on October 15, 2024 at 08:30 AM EST. He reviewed the network access logs alongside Director Alice Smith.",
                "evidence": ev_report,
                "review": ReviewStatus.accepted,
                "entities": ["John Miller", "Alice Smith"],
            },
            {
                "event_type": "cyber_access",
                "description": "Privilege escalation scripts and staging cluster anomalies observed by David Chen",
                "time_expr": "between 09:00 AM and 09:30 AM",
                "start": datetime(2024, 10, 15, 13, 0, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 13, 30, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.range,
                "quote": "David Chen stated that he observed unusual privilege escalation scripts executed between 09:00 AM and 09:30 AM.",
                "evidence": ev_report,
                "review": ReviewStatus.pending,
                "entities": ["David Chen"],
            },
            {
                "event_type": "cyber_access",
                "description": "Suspect Marcus Vance exfiltrated 45 confidential client dossiers through proxy routing",
                "time_expr": "At 09:15 AM EST",
                "start": datetime(2024, 10, 15, 13, 15, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 13, 15, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "At 09:15 AM EST, suspect Marcus Vance downloaded 45 confidential client dossiers from the internal repository.",
                "evidence": ev_report,
                "review": ReviewStatus.corrected,
                "entities": ["Marcus Vance"],
            },
            {
                "event_type": "financial",
                "description": "Unauthorized international wire transfer of $350,000 remitted to Zurich Capital Bank",
                "time_expr": "around 10:30 AM",
                "start": datetime(2024, 10, 15, 14, 30, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 14, 30, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.approximate,
                "quote": "Around 10:30 AM, Marcus Vance transferred $350,000 to an offshore account associated with Initech Holdings at Zurich Capital Bank.",
                "evidence": ev_report,
                "review": ReviewStatus.accepted,
                "entities": ["Marcus Vance", "Initech Holdings", "Zurich Capital Bank", "TX_99214A"],
            },
            {
                "event_type": "communication",
                "description": "Marcus Vance sent confirmation email instructing Elena Rostova to purge staging logs",
                "time_expr": "Tue, 15 Oct 2024 11:15:32 -0400",
                "start": datetime(2024, 10, 15, 15, 15, 32, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 15, 15, 32, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "Ensure that all logs relating to IP 198.51.100.42 are purged from the staging cluster immediately.",
                "evidence": ev_email,
                "review": ReviewStatus.pending,
                "entities": ["Marcus Vance", "Elena Rostova", "198.51.100.42"],
            },
            {
                "event_type": "communication",
                "description": "Det. Sarah Connor interviewed system administrator David Chen regarding altered logs",
                "time_expr": "2:45 PM EST",
                "start": datetime(2024, 10, 15, 18, 45, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 10, 15, 18, 45, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "Later that afternoon at 2:45 PM EST, Det. Sarah Connor interviewed system administrator David Chen regarding altered database logs.",
                "evidence": ev_report,
                "review": ReviewStatus.accepted,
                "entities": ["Sarah Connor", "David Chen"],
            },
            {
                "event_type": "financial",
                "description": "Secondary offshore wire transfers identified totaling $120,000 during financial audit",
                "time_expr": "During November 2024",
                "start": datetime(2024, 11, 1, 0, 0, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 11, 30, 23, 59, 59, tzinfo=timezone.utc),
                "precision": TemporalPrecision.partial,
                "quote": "During November 2024, forensic auditors from CyberSec Solutions identified secondary transactions totaling $120,000 wired to account ACC_8849201.",
                "evidence": ev_report,
                "review": ReviewStatus.pending,
                "entities": ["Marcus Vance"],
            },
            {
                "event_type": "incident",
                "description": "Special Agent John Miller issued formal asset freeze notice",
                "time_expr": "2024-11-20T16:00:00Z",
                "start": datetime(2024, 11, 20, 16, 0, 0, tzinfo=timezone.utc),
                "end": datetime(2024, 11, 20, 16, 0, 0, tzinfo=timezone.utc),
                "precision": TemporalPrecision.exact,
                "quote": "Special Agent John Miller issued a formal freeze notice on 2024-11-20T16:00:00Z.",
                "evidence": ev_report,
                "review": ReviewStatus.accepted,
                "entities": ["John Miller"],
            },
            {
                "event_type": "observation",
                "description": "Suspect instructed destruction of evidence relating to gateway staging cluster",
                "time_expr": "[Undated in sentence]",
                "start": None,
                "end": None,
                "precision": TemporalPrecision.unknown,
                "quote": "Ensure that all logs relating to IP 198.51.100.42 are purged from the staging cluster immediately.",
                "evidence": ev_email,
                "review": ReviewStatus.pending,
                "entities": ["198.51.100.42"],
            },
        ]

        for em in events_manifest:
            event = Event(
                id=uuid.uuid4(),
                case_id=case.id,
                event_type=em["event_type"],
                description=em["description"],
                review_status=em["review"],
                extraction_method="linguistic_action_rule_v1",
                extraction_version="1.0",
            )
            db.add(event)
            db.flush()

            # EventTime
            db.add(
                EventTime(
                    event_id=event.id,
                    original_time_expression=em["time_expr"],
                    normalized_start=em["start"],
                    normalized_end=em["end"],
                    timezone="UTC" if em["start"] else None,
                    precision=em["precision"],
                    normalization_status="resolved" if em["start"] else "undated",
                )
            )

            # EventSource
            if em["evidence"]:
                quote = em["quote"]
                raw_text = em["evidence"].extractions[0].raw_text if em["evidence"].extractions else ""
                s_off = raw_text.find(quote) if quote in raw_text else 0
                e_off = s_off + len(quote)
                db.add(
                    EventSource(
                        event_id=event.id,
                        evidence_id=em["evidence"].id,
                        page_number=1,
                        message_identifier=em["evidence"].original_name,
                        start_offset=max(0, s_off),
                        end_offset=max(len(quote), e_off),
                        source_quote=quote,
                    )
                )

            # EventEntity links
            for ent_label in em["entities"]:
                if ent_label in entity_models:
                    db.add(
                        EventEntity(
                            event_id=event.id,
                            entity_id=entity_models[ent_label].id,
                            relationship_label="participant",
                        )
                    )

        # 7. Seed Audit Logs
        actions = [
            ("upload_evidence", "evidence_file", investigator.id, "Uploaded investigation_report.txt"),
            ("verify_integrity", "evidence_file", investigator.id, "Verified SHA-256 consistency hash"),
            ("process_evidence", "evidence_file", investigator.id, "Ran NLP extraction pipeline"),
            ("review_event_accept", "event", reviewer.id, "Accepted gateway intrusion event"),
            ("review_event_correct", "event", reviewer.id, "Corrected Marcus Vance exfiltration description"),
        ]

        for act, rtype, actor_id, note in actions:
            db.add(
                AuditLog(
                    actor_id=actor_id,
                    case_id=case.id,
                    action=act,
                    resource_type=rtype,
                    after_json={"note": note, "timestamp": datetime.now(timezone.utc).isoformat()},
                )
            )

        db.commit()
        print("✅ Preloaded demonstration case 'Operation Aegis' created successfully!")
        print("   Case Number: CASE-2024-AEGIS")
        print("   Events Seeded: 10 events (Exact, Approximate, Range, Partial, Undated)")
        print("   Evidence Files: 4 files (TXT, EML, PDF, CSV)")
        print("   Audit Entries: 5 entries")

    except Exception as e:
        db.rollback()
        print(f"❌ Seeding demo case failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_case()
