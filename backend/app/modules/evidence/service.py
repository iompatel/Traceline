"""
Evidence Intake, Storage, and Processing Service.

Responsibilities:
- Validates uploaded evidence files (format allowlist, size limits).
- Generates server-side storage keys and computes SHA-256 integrity digests.
- Stores original unmodified evidence files in private local storage.
- Dispatches documents to ingestion adapters and NLP pipeline.
- Persists entities, candidate events, temporal links, and source quotations in PostgreSQL.
- Provides SHA-256 consistency verification.
"""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import shutil
from typing import BinaryIO
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AuditLog,
    Case,
    CaseMembership,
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
    ReviewStatus,
    TemporalPrecision,
    User,
)
from app.modules.audit.service import AuditService
from app.modules.ingestion.adapters import DocumentIngestionService
from app.modules.nlp.events import EventExtractor


class EvidenceService:
    """Handles evidence lifecycle, integrity, and extraction persistence."""

    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)
        self.ingestion_service = DocumentIngestionService()
        self.event_extractor = EventExtractor()

    def upload_evidence(
        self,
        case_id: uuid.UUID,
        uploader: User,
        upload_file: UploadFile,
    ) -> EvidenceFile:
        """
        Stream upload, compute SHA-256, store safely in isolated disk storage,
        and create an evidence_files record with ingestion_status='pending'.
        """
        # 1. Format validation
        filename = upload_file.filename or "unnamed_file"
        ext = Path(filename).suffix.lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File extension '{ext}' is not permitted. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}",
            )

        # 2. Server-generated storage identifier (avoids path traversal)
        storage_uuid = uuid.uuid4()
        storage_filename = f"{storage_uuid}{ext}"
        target_dir = settings.evidence_storage_path
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / storage_filename

        # 3. Stream write while computing SHA-256 and enforcing byte limit
        hasher = hashlib.sha256()
        bytes_written = 0

        try:
            with open(target_path, "wb") as buffer:
                while chunk := upload_file.file.read(64 * 1024):
                    bytes_written += len(chunk)
                    if bytes_written > settings.MAX_UPLOAD_BYTES:
                        buffer.close()
                        if target_path.exists():
                            target_path.unlink()
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_BYTES // (1024 * 1024)}MB.",
                        )
                    hasher.update(chunk)
                    buffer.write(chunk)
        except HTTPException:
            raise
        except Exception as e:
            if target_path.exists():
                target_path.unlink()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to write evidence to disk: {e}",
            )

        sha256_digest = hasher.hexdigest()
        detected_media_type = upload_file.content_type or "application/octet-stream"

        # 4. Save record in database
        evidence = EvidenceFile(
            id=storage_uuid,
            case_id=case_id,
            original_name=filename,
            storage_key=storage_filename,
            sha256=sha256_digest,
            media_type=detected_media_type,
            size_bytes=bytes_written,
            ingestion_status=IngestionStatus.pending,
            uploaded_by=uploader.id,
        )
        self.db.add(evidence)
        self.db.flush()

        # Audit log entry
        self.audit.log(
            actor_id=uploader.id,
            action="upload_evidence",
            resource_type="evidence_file",
            resource_id=evidence.id,
            case_id=case_id,
            after={
                "original_name": filename,
                "sha256": sha256_digest,
                "size_bytes": bytes_written,
            },
        )
        self.db.commit()
        self.db.refresh(evidence)
        return evidence

    def verify_integrity(self, evidence_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
        """
        Recompute SHA-256 of stored evidence file and compare with recorded database digest.
        A positive comparison confirms consistency with the recorded upload digest.
        """
        evidence = self.db.get(EvidenceFile, evidence_id)
        if not evidence:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

        target_path = settings.evidence_storage_path / evidence.storage_key
        if not target_path.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Underlying evidence file missing from storage.",
            )

        hasher = hashlib.sha256()
        with open(target_path, "rb") as f:
            while chunk := f.read(64 * 1024):
                hasher.update(chunk)
        current_hash = hasher.hexdigest()

        is_consistent = (current_hash == evidence.sha256)

        # Audit log integrity check
        self.audit.log(
            actor_id=actor_id,
            action="verify_integrity",
            resource_type="evidence_file",
            resource_id=evidence.id,
            case_id=evidence.case_id,
            after={
                "recorded_sha256": evidence.sha256,
                "current_sha256": current_hash,
                "consistent": is_consistent,
            },
        )
        self.db.commit()

        return {
            "evidence_id": evidence.id,
            "original_name": evidence.original_name,
            "recorded_sha256": evidence.sha256,
            "current_sha256": current_hash,
            "integrity_consistent": is_consistent,
            "checked_at": datetime.now(timezone.utc),
            "note": (
                "Consistency indicates the current file content matches the SHA-256 hash recorded at ingestion. "
                "This does not certify forensic origin or chain of custody prior to upload."
            ),
        }

    def process_evidence(self, evidence_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
        """
        Execute document text extraction, entity recognition, and event extraction.
        Persists results and links candidate events to source quotations.
        """
        evidence = self.db.get(EvidenceFile, evidence_id)
        if not evidence:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

        evidence.ingestion_status = IngestionStatus.processing
        job = ProcessingJob(
            evidence_id=evidence.id,
            job_type="ingestion_and_nlp",
            status=JobStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(job)
        self.db.commit()

        target_path = settings.evidence_storage_path / evidence.storage_key
        try:
            # 1. Document Ingestion
            extraction_result = self.ingestion_service.ingest(
                target_path, evidence.media_type, evidence.original_name
            )

            # Persist extraction record
            extraction_rec = EvidenceExtraction(
                evidence_id=evidence.id,
                extraction_version="1.0",
                processor_version=extraction_result.processor_version,
                raw_text=extraction_result.full_text,
                extraction_status="completed",
                warnings={"warnings": extraction_result.warnings} if extraction_result.warnings else None,
            )
            self.db.add(extraction_rec)
            self.db.flush()

            # 2. NLP Event Extraction
            candidate_events = self.event_extractor.extract_events(
                full_text=extraction_result.full_text,
                page_number=1,
                message_identifier=evidence.original_name,
            )

            # 3. Persist Entities and Events
            # Maintain a mapping of canonical label to Entity model
            entity_cache: dict[str, Entity] = {}

            # Pre-load existing entities for this case
            existing_entities = self.db.execute(
                select(Entity).where(Entity.case_id == evidence.case_id)
            ).scalars().all()
            for ent in existing_entities:
                entity_cache[(ent.entity_type, ent.canonical_label.lower())] = ent

            events_created = 0
            for cand in candidate_events:
                # Create Event
                event = Event(
                    case_id=evidence.case_id,
                    event_type=cand.event_type,
                    description=cand.description,
                    review_status=ReviewStatus.pending,
                    extraction_method=cand.extraction_method,
                    extraction_version=cand.extraction_version,
                )
                self.db.add(event)
                self.db.flush()

                # Add EventTime
                t_info = cand.temporal_info
                prec = TemporalPrecision(t_info.precision) if t_info.precision in TemporalPrecision._value2member_map_ else TemporalPrecision.unknown
                event_time = EventTime(
                    event_id=event.id,
                    original_time_expression=t_info.raw_expression,
                    normalized_start=t_info.normalized_start,
                    normalized_end=t_info.normalized_end,
                    timezone=t_info.timezone_str,
                    precision=prec,
                    normalization_status=t_info.normalization_status,
                )
                self.db.add(event_time)

                # Add EventSource
                event_source = EventSource(
                    event_id=event.id,
                    evidence_id=evidence.id,
                    page_number=cand.page_number,
                    message_identifier=cand.message_identifier,
                    start_offset=cand.start_offset,
                    end_offset=cand.end_offset,
                    source_quote=cand.supporting_quote,
                )
                self.db.add(event_source)

                # Link or create Entities
                for ent_info in cand.entities:
                    key = (ent_info.label, ent_info.text.strip().lower())
                    if key not in entity_cache:
                        db_entity = Entity(
                            case_id=evidence.case_id,
                            entity_type=ent_info.label,
                            canonical_label=ent_info.text.strip(),
                            metadata_={"source": ent_info.source, "confidence": ent_info.confidence},
                        )
                        self.db.add(db_entity)
                        self.db.flush()
                        entity_cache[key] = db_entity
                    else:
                        db_entity = entity_cache[key]

                    # Link event to entity
                    link = EventEntity(
                        event_id=event.id,
                        entity_id=db_entity.id,
                        relationship_label="participant",
                    )
                    self.db.add(link)

                events_created += 1

            # Update job and evidence status
            job.status = JobStatus.completed
            job.completed_at = datetime.now(timezone.utc)
            evidence.ingestion_status = IngestionStatus.completed

            self.audit.log(
                actor_id=actor_id,
                action="process_evidence",
                resource_type="evidence_file",
                resource_id=evidence.id,
                case_id=evidence.case_id,
                after={
                    "events_extracted": events_created,
                    "segments_count": len(extraction_result.segments),
                },
            )
            self.db.commit()

            return {
                "evidence_id": evidence.id,
                "status": "completed",
                "events_extracted": events_created,
                "segments": len(extraction_result.segments),
                "warnings": extraction_result.warnings,
            }

        except Exception as e:
            self.db.rollback()
            evidence.ingestion_status = IngestionStatus.failed
            job.status = JobStatus.failed
            job.error_message = str(e)
            job.completed_at = datetime.now(timezone.utc)
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Evidence processing failed: {e}",
            )
