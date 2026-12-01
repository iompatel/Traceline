"""
Evidence intake, integrity verification, and processing API routes.
"""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.db.models import (
    Event,
    EventEntity,
    EventSource,
    EventTime,
    EvidenceExtraction,
    EvidenceFile,
    ProcessingJob,
    User,
)
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import CurrentUser, require_case_access, require_role
from app.modules.evidence.service import EvidenceService
from app.schemas.evidence import (
    EvidenceListResponse,
    EvidenceResponse,
    EvidenceStatusResponse,
    IntegrityCheckResponse,
    ProcessingJobResponse,
)

router = APIRouter(tags=["Evidence"])


def _evidence_to_response(ev: EvidenceFile) -> EvidenceResponse:
    return EvidenceResponse(
        id=ev.id,
        case_id=ev.case_id,
        original_name=ev.original_name,
        sha256=ev.sha256,
        media_type=ev.media_type,
        size_bytes=ev.size_bytes,
        ingestion_status=ev.ingestion_status.value,
        uploaded_by=ev.uploaded_by,
        uploaded_at=ev.uploaded_at,
    )


@router.post(
    "/cases/{case_id}/evidence",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_evidence(
    case_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """
    Upload a digital evidence file to an authorized case.
    Verifies user case access, enforces file format/size allowlists,
    computes SHA-256, and stores in private local storage.
    """
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator"),
    )
    service = EvidenceService(db)
    evidence = service.upload_evidence(case_id, current_user, file)
    return _evidence_to_response(evidence)


@router.get("/cases/{case_id}/evidence", response_model=EvidenceListResponse)
def list_case_evidence(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """List all evidence files belonging to a specific case. Requires case access."""
    require_case_access(case_id, current_user, db)

    total = (
        db.execute(
            select(func.count(EvidenceFile.id)).where(EvidenceFile.case_id == case_id)
        ).scalar()
        or 0
    )

    evidence_items = (
        db.execute(
            select(EvidenceFile)
            .where(EvidenceFile.case_id == case_id)
            .order_by(EvidenceFile.uploaded_at.desc())
            .offset(skip)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    return EvidenceListResponse(
        evidence=[_evidence_to_response(e) for e in evidence_items],
        total=total,
    )


@router.get("/evidence/{evidence_id}", response_model=EvidenceResponse)
def get_evidence_detail(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Retrieve metadata for a specific evidence item."""
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)
    return _evidence_to_response(evidence)


@router.get("/evidence/{evidence_id}/status", response_model=EvidenceStatusResponse)
def get_evidence_status(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Retrieve ingestion status and processing job history for an evidence file."""
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    jobs = (
        db.execute(
            select(ProcessingJob)
            .where(ProcessingJob.evidence_id == evidence.id)
            .order_by(ProcessingJob.created_at.desc())
        )
        .scalars()
        .all()
    )

    job_responses = [
        ProcessingJobResponse(
            id=j.id,
            job_type=j.job_type,
            status=j.status.value,
            started_at=j.started_at,
            completed_at=j.completed_at,
            error_message=j.error_message,
            created_at=j.created_at,
        )
        for j in jobs
    ]

    return EvidenceStatusResponse(
        id=evidence.id,
        ingestion_status=evidence.ingestion_status.value,
        processing_jobs=job_responses,
    )


@router.post("/evidence/{evidence_id}/process")
def process_evidence(
    evidence_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
    async_mode: bool = Query(
        False,
        alias="async",
        description="Run in background and return 202 immediately; poll /evidence/{id}/status for live progress.",
    ),
):
    """
    Trigger text extraction and NLP entity/event extraction pipeline.
    Authorized for investigators and administrators.

    Default mode blocks until completion. With ?async=true the job is queued
    to a background worker and 202 is returned instantly — the real-time
    mode used by the UI, which polls GET /evidence/{id}/status.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(
        evidence.case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator"),
    )

    service = EvidenceService(db)
    if async_mode:
        job = service.queue_processing(evidence_id, current_user.id)
        # Integration tests run without the process worker. Execute the durable
        # row synchronously there while preserving the production 202 contract.
        if settings.ENVIRONMENT == "testing":
            service.run_queued_job(job.id, evidence_id, current_user.id)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={
                "evidence_id": str(evidence_id),
                "status": "processing",
                "job_id": str(job.id),
                "poll_url": f"/api/v1/evidence/{evidence_id}/status",
            },
        )

    result = service.process_evidence(evidence_id, current_user.id)
    return result


@router.post("/evidence/{evidence_id}/verify-integrity", response_model=IntegrityCheckResponse)
def verify_evidence_integrity(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """
    Compute current SHA-256 hash and compare against database manifest.
    Audited in append-only log.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    service = EvidenceService(db)
    result = service.verify_integrity(evidence_id, current_user.id)
    return IntegrityCheckResponse(**result)


@router.delete("/evidence/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(
    evidence_id: uuid.UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Permanently remove mis-uploaded evidence: deletes the file's events,
    extractions, jobs, database record, and the stored file itself.
    Admin-only (investigators never destroy evidence); fully audit-logged
    with a before-snapshot including the SHA-256 digest.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    case_id = evidence.case_id
    storage_key = evidence.storage_key
    AuditService(db).log(
        actor_id=current_user.id,
        action="delete_evidence",
        resource_type="evidence_file",
        resource_id=evidence.id,
        case_id=evidence.case_id,
        before={
            "original_name": evidence.original_name,
            "sha256": evidence.sha256,
            "size_bytes": evidence.size_bytes,
        },
    )

    # Cascade events sourced from this evidence (children first)
    event_ids = (
        db.execute(select(EventSource.event_id).where(EventSource.evidence_id == evidence_id))
        .scalars()
        .all()
    )
    if event_ids:
        db.execute(delete(EventEntity).where(EventEntity.event_id.in_(event_ids)))
        db.execute(delete(EventTime).where(EventTime.event_id.in_(event_ids)))
        db.execute(delete(EventSource).where(EventSource.event_id.in_(event_ids)))
        db.execute(delete(Event).where(Event.id.in_(event_ids)))
        EvidenceService(db).delete_orphan_entities(case_id)

    db.execute(delete(ProcessingJob).where(ProcessingJob.evidence_id == evidence_id))
    db.execute(delete(EvidenceExtraction).where(EvidenceExtraction.evidence_id == evidence_id))
    db.delete(evidence)
    db.commit()

    # Best-effort removal of the stored file after the record is gone
    file_path = settings.evidence_storage_path / storage_key
    try:
        if file_path.exists():
            file_path.unlink()
    except OSError:
        pass


@router.get("/evidence/{evidence_id}/text")
def get_extracted_text(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Get the normalized extracted text and any warnings for inspector UI."""
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    # Latest extraction wins (re-processing replaces the record; this also
    # tolerates any duplicate rows left by older versions).
    extraction = db.execute(
        select(EvidenceExtraction)
        .where(EvidenceExtraction.evidence_id == evidence.id)
        .order_by(EvidenceExtraction.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if not extraction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No extracted text available yet. Trigger processing first.",
        )

    return {
        "evidence_id": evidence.id,
        "original_name": evidence.original_name,
        "extraction_status": extraction.extraction_status,
        "raw_text": extraction.raw_text,
        "warnings": extraction.warnings,
        "nlp_metadata": extraction.nlp_metadata,
        "created_at": extraction.created_at,
    }


@router.get("/evidence/{evidence_id}/download")
def download_evidence(
    evidence_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator", "reviewer", "approver")),
    db: Session = Depends(get_db),
):
    """
    Authorized evidence file download.
    Viewers are read-only and can inspect the timeline/extracted text, but
    cannot download the raw evidence file.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(
        evidence.case_id,
        current_user,
        db,
        allowed_membership_roles=(
            "lead_investigator",
            "investigator",
            "reviewer",
            "approver",
        ),
    )

    file_path = settings.evidence_storage_path / evidence.storage_key
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="File missing from storage."
        )

    AuditService(db).log(
        actor_id=current_user.id,
        action="download_evidence",
        resource_type="evidence_file",
        resource_id=evidence.id,
        case_id=evidence.case_id,
        after={"original_name": evidence.original_name},
    )
    db.commit()

    return FileResponse(
        path=str(file_path),
        filename=evidence.original_name,
        media_type=evidence.media_type,
    )
