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

import hashlib
import logging
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from dateutil import parser as dateutil_parser
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    ApprovalStatus,
    Case,
    Entity,
    Event,
    EventComment,
    EventEntity,
    EventSource,
    EventStar,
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
from app.modules.nlp.document_analysis import DocumentAnalyzer
from app.modules.nlp.events import EventExtractor
from app.modules.notifications.service import NotificationService

logger = logging.getLogger("traceline.evidence")


class EvidenceService:
    """Handles evidence lifecycle, integrity, and extraction persistence."""

    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)
        self.ingestion_service = DocumentIngestionService()
        self.event_extractor = EventExtractor()
        self.document_analyzer = DocumentAnalyzer()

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
        # 1. Format validation: extension allowlist + filename sanity +
        #    content sniffing (magic bytes) — a renamed executable must fail.
        filename = upload_file.filename or "unnamed_file"
        if (
            len(filename) > 255
            or any(ord(c) < 32 for c in filename)
            or "/" in filename
            or "\\" in filename
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file name.",
            )
        ext = Path(filename).suffix.lower()
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File extension '{ext}' is not permitted. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}",
            )

        # Content sniffing: the first bytes must match the claimed type.
        header = upload_file.file.read(16)
        upload_file.file.seek(0)
        text_types = {".txt", ".log", ".eml", ".csv"}
        if ext == ".pdf" and not header.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a PDF document.",
            )
        if ext == ".docx" and not header.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a DOCX document.",
            )
        if ext == ".docx":
            try:
                with zipfile.ZipFile(upload_file.file) as archive:
                    names = set(archive.namelist())
                    if not {"[Content_Types].xml", "word/document.xml"}.issubset(names):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="ZIP content is not a valid DOCX document.",
                        )
                    total_uncompressed = sum(item.file_size for item in archive.infolist())
                    if total_uncompressed > settings.MAX_UPLOAD_BYTES * 10:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail="DOCX expands beyond the safe processing limit.",
                        )
                    if any(item.flag_bits & 0x1 for item in archive.infolist()):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Encrypted DOCX archives are not supported.",
                        )
            except zipfile.BadZipFile:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File content does not match a valid DOCX archive.",
                )
            finally:
                upload_file.file.seek(0)
        if ext in text_types and (
            b"\x00" in header or header[:2] == b"MZ" or header[:4] == b"\x7fELF"
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content is binary and does not match a text format.",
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
        except Exception:
            if target_path.exists():
                target_path.unlink()
            logger.exception("Evidence write failed for upload %s", filename)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store the uploaded file.",
            )

        sha256_digest = hasher.hexdigest()
        media_types = {
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".log": "text/plain",
            ".eml": "message/rfc822",
            ".csv": "text/csv",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }
        detected_media_type = media_types[ext]

        # Serialize duplicate checks per case. This closes the race where two
        # identical uploads both pass a read-before-write duplicate query.
        self.db.execute(select(Case.id).where(Case.id == case_id).with_for_update())

        # Duplicate detection: the same content already ingested in this case
        # is a chain-of-custody signal, not a second piece of evidence.
        duplicate = self.db.execute(
            select(EvidenceFile.id).where(
                EvidenceFile.case_id == case_id,
                EvidenceFile.sha256 == sha256_digest,
            )
        ).scalar_one_or_none()
        if duplicate:
            target_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This file's SHA-256 matches evidence already in this case — identical content was uploaded before.",
            )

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
        try:
            self.db.add(evidence)
            self.db.flush()

            NotificationService(self.db).notify_case_members(
                case_id,
                uploader.id,
                title="Evidence uploaded",
                message=f"{uploader.full_name} uploaded '{filename}' to the case.",
                type="info",
            )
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
            # Originals are not edited in place. Directory ownership still lets
            # an authorized deletion unlink the file when policy permits it.
            target_path.chmod(0o440)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            target_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Identical evidence was uploaded concurrently.",
            )
        except Exception:
            self.db.rollback()
            target_path.unlink(missing_ok=True)
            raise
        self.db.refresh(evidence)
        return evidence

    def verify_integrity(self, evidence_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
        """
        Recompute SHA-256 of stored evidence file and compare with recorded database digest.
        A positive comparison confirms consistency with the recorded upload digest.
        """
        evidence = self.db.execute(
            select(EvidenceFile).where(EvidenceFile.id == evidence_id).with_for_update()
        ).scalar_one_or_none()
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

        is_consistent = current_hash == evidence.sha256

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
            "checked_at": datetime.now(UTC),
            "note": (
                "Consistency indicates the current file content matches the SHA-256 hash recorded at ingestion. "
                "This does not certify forensic origin or chain of custody prior to upload."
            ),
        }

    # ── Processing pipeline ────────────────────────────────────────
    # Two entry points share one pipeline core:
    # - process_evidence(): synchronous, blocks the request until done.
    # - queue_processing() + run_queued_job(): the real-time path. The API
    #   returns 202 immediately and a background worker executes the job;
    #   clients poll GET /evidence/{id}/status for live progress.

    def process_evidence(self, evidence_id: uuid.UUID, actor_id: uuid.UUID) -> dict:
        """
        Execute document text extraction, entity recognition, and event extraction
        synchronously. Persists results and links candidate events to source quotations.
        """
        evidence = self.db.get(EvidenceFile, evidence_id)
        if not evidence:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

        self._assert_reprocessing_safe(evidence_id)
        if evidence.ingestion_status == IngestionStatus.processing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Evidence is already being processed.",
            )
        active = self.db.execute(
            select(ProcessingJob.id).where(
                ProcessingJob.evidence_id == evidence_id,
                ProcessingJob.status.in_((JobStatus.queued, JobStatus.running)),
            )
        ).first()
        if active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Evidence is already being processed."
            )

        evidence.ingestion_status = IngestionStatus.processing
        job = ProcessingJob(
            evidence_id=evidence.id,
            requested_by=actor_id,
            job_type="ingestion_and_nlp",
            status=JobStatus.running,
            started_at=datetime.now(UTC),
        )
        self.db.add(job)
        self.db.commit()

        try:
            result = self._execute_pipeline(evidence, job, actor_id)
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            # Re-fetch after rollback — in-memory copies are expired.
            evidence = self.db.get(EvidenceFile, evidence_id)
            failed_job = self.db.get(ProcessingJob, job.id)
            if evidence:
                evidence.ingestion_status = IngestionStatus.failed
            if failed_job:
                failed_job.status = JobStatus.failed
                failed_job.error_message = (
                    "Processing failed. See server logs for the diagnostic reference."
                )
                failed_job.completed_at = datetime.now(UTC)
            if evidence:
                NotificationService(self.db).create(
                    user_id=actor_id,
                    title="Evidence processing failed",
                    message=f"Processing of '{evidence.original_name}' failed. An administrator can review the server logs.",
                    type="error",
                )
            self.db.commit()
            logger.exception("Evidence processing failed for %s", evidence_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Evidence processing failed. The error has been logged for the administrator.",
            )

    def queue_processing(self, evidence_id: uuid.UUID, actor_id: uuid.UUID) -> ProcessingJob:
        """
        Mark evidence as processing and create a queued job without running it.
        A durable database worker leases the row after the API returns 202;
        clients poll the status endpoint for progress.
        """
        evidence = self.db.execute(
            select(EvidenceFile).where(EvidenceFile.id == evidence_id).with_for_update()
        ).scalar_one_or_none()
        if not evidence:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")

        self._assert_reprocessing_safe(evidence_id)
        if evidence.ingestion_status == IngestionStatus.processing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Evidence is already being processed.",
            )
        active = self.db.execute(
            select(ProcessingJob.id).where(
                ProcessingJob.evidence_id == evidence_id,
                ProcessingJob.status.in_((JobStatus.queued, JobStatus.running)),
            )
        ).first()
        if active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Evidence is already being processed.",
            )

        evidence.ingestion_status = IngestionStatus.processing
        job = ProcessingJob(
            evidence_id=evidence.id,
            requested_by=actor_id,
            job_type="ingestion_and_nlp",
            status=JobStatus.queued,
        )
        self.db.add(job)
        self.audit.log(
            actor_id=actor_id,
            action="queue_process_evidence",
            resource_type="evidence_file",
            resource_id=evidence.id,
            case_id=evidence.case_id,
            after={"mode": "background"},
        )
        self.db.commit()
        self.db.refresh(job)
        return job

    def run_queued_job(
        self,
        job_id: uuid.UUID,
        evidence_id: uuid.UUID,
        actor_id: uuid.UUID | None,
    ) -> None:
        """
        Execute a queued job on this service's own DB session. Designed to run
        inside a background task with a fresh session; records failures on the
        job instead of raising.
        """
        job = self.db.get(ProcessingJob, job_id)
        evidence = self.db.get(EvidenceFile, evidence_id)
        if not job or not evidence:
            logger.error("Queued job %s or evidence %s missing; skipping.", job_id, evidence_id)
            return

        actor_id = actor_id or evidence.uploaded_by
        job.status = JobStatus.running
        job.started_at = job.started_at or datetime.now(UTC)
        self.db.commit()

        try:
            self._assert_reprocessing_safe(evidence_id)
            self._execute_pipeline(evidence, job, actor_id)
            self.db.commit()
        except HTTPException as e:
            self.db.rollback()
            job = self.db.get(ProcessingJob, job_id)
            evidence = self.db.get(EvidenceFile, evidence_id)
            if job:
                job.status = JobStatus.failed
                job.error_message = e.detail
                job.completed_at = datetime.now(UTC)
                job.locked_at = None
                job.worker_id = None
            if evidence:
                evidence.ingestion_status = IngestionStatus.completed
            self.db.commit()
        except Exception:
            self.db.rollback()
            job = self.db.get(ProcessingJob, job_id)
            evidence = self.db.get(EvidenceFile, evidence_id)
            retrying = bool(job and job.attempts < settings.JOB_MAX_ATTEMPTS)
            if job:
                job.status = JobStatus.queued if retrying else JobStatus.failed
                job.error_message = (
                    "A processing attempt failed and will be retried."
                    if retrying
                    else "Processing failed after all retry attempts."
                )
                job.completed_at = None if retrying else datetime.now(UTC)
                job.locked_at = None
                job.worker_id = None
            if evidence:
                evidence.ingestion_status = (
                    IngestionStatus.processing if retrying else IngestionStatus.failed
                )
                if not retrying:
                    NotificationService(self.db).create(
                        user_id=actor_id,
                        title="Evidence processing failed",
                        message=(
                            f"Processing of '{evidence.original_name}' failed after "
                            "all retry attempts. An administrator can review server logs."
                        ),
                        type="error",
                    )
            self.db.commit()
            logger.exception("Background evidence processing failed for %s", evidence_id)

    def _execute_pipeline(
        self, evidence: EvidenceFile, job: ProcessingJob, actor_id: uuid.UUID
    ) -> dict:
        """
        Ingest text, run the NLP pipeline, and persist grounded events.
        Replaces any events previously extracted from this evidence file
        (idempotent re-processing). Caller is responsible for committing.
        """
        target_path = settings.evidence_storage_path / evidence.storage_key

        # 1. Document Ingestion
        extraction_result = self.ingestion_service.ingest(
            target_path, evidence.media_type, evidence.original_name
        )
        document_analysis = self.document_analyzer.analyze(
            extraction_result.full_text,
            filename=evidence.original_name,
            media_type=evidence.media_type,
        )

        # Persist extraction record, replacing any previous extraction for this
        # evidence (re-processing rewrites the text; stale rows would break the
        # single-extraction "View Text" lookup and duplicate search hits).
        self.db.execute(
            delete(EvidenceExtraction).where(EvidenceExtraction.evidence_id == evidence.id)
        )
        extraction_rec = EvidenceExtraction(
            evidence_id=evidence.id,
            extraction_version="1.0",
            processor_version=extraction_result.processor_version,
            raw_text=extraction_result.full_text,
            extraction_status="completed",
            warnings={"warnings": extraction_result.warnings}
            if extraction_result.warnings
            else None,
            nlp_metadata=document_analysis,
        )
        self.db.add(extraction_rec)
        self.db.flush()

        # 2. Idempotency: remove events previously extracted from this evidence
        #    so re-processing never duplicates the timeline.
        prior_event_ids = (
            self.db.execute(
                select(EventSource.event_id).where(EventSource.evidence_id == evidence.id)
            )
            .scalars()
            .all()
        )
        if prior_event_ids:
            self.db.execute(delete(EventEntity).where(EventEntity.event_id.in_(prior_event_ids)))
            self.db.execute(delete(EventTime).where(EventTime.event_id.in_(prior_event_ids)))
            self.db.execute(delete(EventSource).where(EventSource.event_id.in_(prior_event_ids)))
            self.db.execute(delete(Event).where(Event.id.in_(prior_event_ids)))
            self.delete_orphan_entities(evidence.case_id)

        # 3. NLP Event Extraction over the full text (preserves cross-page
        #    contextual time inheritance), then map each event back to the
        #    page/message segment it originated from.
        reference_date = None
        for segment in extraction_result.segments:
            source_date = segment.metadata.get("date")
            if not source_date:
                continue
            try:
                parsed_reference = dateutil_parser.parse(str(source_date))
                if parsed_reference.tzinfo is not None:
                    reference_date = parsed_reference
                    break
            except (TypeError, ValueError, OverflowError):
                continue

        candidate_events = self.event_extractor.extract_events(
            full_text=extraction_result.full_text,
            page_number=1,
            message_identifier=evidence.original_name,
            reference_date=reference_date,
        )

        segments = extraction_result.segments

        def _locate_segment(offset: int):
            for seg in segments:
                if seg.start_offset <= offset < seg.end_offset:
                    return seg
            return None

        # 4. Persist Entities and Events
        # Maintain a mapping of canonical label to Entity model
        entity_cache: dict[tuple[str, str], Entity] = {}

        # Pre-load existing entities for this case
        existing_entities = (
            self.db.execute(select(Entity).where(Entity.case_id == evidence.case_id))
            .scalars()
            .all()
        )
        for ent in existing_entities:
            canonical = self.event_extractor.ner.canonicalize(ent.entity_type, ent.canonical_label)
            key = (ent.entity_type, canonical.casefold())
            if key not in entity_cache:
                if canonical and canonical != ent.canonical_label:
                    metadata = dict(ent.metadata_ or {})
                    aliases = list(metadata.get("aliases", []))
                    if ent.canonical_label not in aliases:
                        aliases.append(ent.canonical_label)
                    metadata["aliases"] = aliases[:50]
                    ent.canonical_label = canonical
                    ent.metadata_ = metadata
                entity_cache[key] = ent

        events_created = 0
        for cand in candidate_events:
            seg = _locate_segment(cand.start_offset)
            event_page = (seg.page_number if seg and seg.page_number else None) or cand.page_number
            event_msg = (
                seg.message_identifier if seg and seg.message_identifier else None
            ) or cand.message_identifier

            # Create Event
            event = Event(
                case_id=evidence.case_id,
                event_type=cand.event_type,
                description=cand.description,
                review_status=ReviewStatus.pending,
                extraction_method=cand.extraction_method,
                extraction_version=cand.extraction_version,
                confidence=cand.confidence,
                is_inferred=cand.is_inferred,
                approval_status=ApprovalStatus.not_ready,
            )
            self.db.add(event)
            self.db.flush()

            # Add EventTime
            t_info = cand.temporal_info
            prec = (
                TemporalPrecision(t_info.precision)
                if t_info.precision in TemporalPrecision._value2member_map_
                else TemporalPrecision.unknown
            )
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

            # Add EventSource (with real page/message attribution)
            event_source = EventSource(
                event_id=event.id,
                evidence_id=evidence.id,
                page_number=event_page,
                message_identifier=event_msg,
                start_offset=cand.start_offset,
                end_offset=cand.end_offset,
                source_quote=cand.supporting_quote,
            )
            self.db.add(event_source)

            # Link or create Entities (deduped per event — the same surface form
            # can legitimately appear multiple times in one sentence, but the
            # event_entities primary key allows only one link per pair)
            linked_entity_ids: set[uuid.UUID] = set()
            for ent_info in cand.entities:
                surface = ent_info.text.strip()
                canonical_label = self.event_extractor.ner.canonicalize(ent_info.label, surface)
                key = (ent_info.label, canonical_label.casefold())
                if key not in entity_cache:
                    db_entity = Entity(
                        case_id=evidence.case_id,
                        entity_type=ent_info.label,
                        canonical_label=canonical_label,
                        metadata_={
                            "source": ent_info.source,
                            "confidence": ent_info.confidence,
                            "aliases": [surface],
                            "mention_count": 1,
                        },
                    )
                    self.db.add(db_entity)
                    self.db.flush()
                    entity_cache[key] = db_entity
                else:
                    db_entity = entity_cache[key]
                    metadata = dict(db_entity.metadata_ or {})
                    aliases = list(metadata.get("aliases", []))
                    if surface not in aliases:
                        aliases.append(surface)
                    metadata["aliases"] = aliases[:50]
                    metadata["mention_count"] = int(metadata.get("mention_count", 0)) + 1
                    metadata["confidence"] = max(
                        float(metadata.get("confidence", 0)), ent_info.confidence
                    )
                    db_entity.metadata_ = metadata

                if db_entity.id in linked_entity_ids:
                    continue
                linked_entity_ids.add(db_entity.id)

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
        job.completed_at = datetime.now(UTC)
        job.error_message = None
        job.locked_at = None
        job.worker_id = None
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
        NotificationService(self.db).notify_case_members(
            evidence.case_id,
            actor_id,
            title="Evidence processed",
            message=(
                f"{events_created} candidate events extracted from "
                f"'{evidence.original_name}' and added to the timeline."
            ),
            type="success" if events_created else "info",
        )

        return {
            "evidence_id": evidence.id,
            "status": "completed",
            "events_extracted": events_created,
            "segments": len(extraction_result.segments),
            "warnings": extraction_result.warnings,
        }

    def _assert_reprocessing_safe(self, evidence_id: uuid.UUID) -> None:
        """Never erase decisions, stars, or discussion during reprocessing."""
        event_ids = (
            self.db.execute(
                select(EventSource.event_id).where(EventSource.evidence_id == evidence_id)
            )
            .scalars()
            .all()
        )
        if not event_ids:
            return
        reviewed = self.db.execute(
            select(Event.id)
            .where(
                Event.id.in_(event_ids),
                Event.review_status != ReviewStatus.pending,
            )
            .limit(1)
        ).first()
        discussed = self.db.execute(
            select(EventComment.id).where(EventComment.event_id.in_(event_ids)).limit(1)
        ).first()
        starred = self.db.execute(
            select(EventStar.event_id).where(EventStar.event_id.in_(event_ids)).limit(1)
        ).first()
        if reviewed or discussed or starred:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Reprocessing is blocked because extracted events contain human review, "
                    "stars, or discussion. Upload a new evidence version instead."
                ),
            )

    def delete_orphan_entities(self, case_id: uuid.UUID) -> None:
        """Remove case entities no longer linked to any event."""
        linked = select(EventEntity.entity_id).where(EventEntity.entity_id == Entity.id).exists()
        self.db.execute(delete(Entity).where(Entity.case_id == case_id, ~linked))
