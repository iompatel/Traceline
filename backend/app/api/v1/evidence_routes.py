"""
Evidence intake, integrity verification, and processing API routes.
"""

from pathlib import Path
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.db.models import Case, EvidenceExtraction, EvidenceFile, ProcessingJob, User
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


@router.post("/cases/{case_id}/evidence", response_model=EvidenceResponse, status_code=status.HTTP_201_CREATED)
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
    require_case_access(case_id, current_user, db)
    service = EvidenceService(db)
    evidence = service.upload_evidence(case_id, current_user, file)
    return _evidence_to_response(evidence)


@router.get("/cases/{case_id}/evidence", response_model=EvidenceListResponse)
def list_case_evidence(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
):
    """List all evidence files belonging to a specific case. Requires case access."""
    require_case_access(case_id, current_user, db)

    total = db.execute(
        select(func.count(EvidenceFile.id)).where(EvidenceFile.case_id == case_id)
    ).scalar() or 0

    evidence_items = db.execute(
        select(EvidenceFile)
        .where(EvidenceFile.case_id == case_id)
        .order_by(EvidenceFile.uploaded_at.desc())
        .offset(skip)
        .limit(limit)
    ).scalars().all()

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

    jobs = db.execute(
        select(ProcessingJob)
        .where(ProcessingJob.evidence_id == evidence.id)
        .order_by(ProcessingJob.created_at.desc())
    ).scalars().all()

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
):
    """
    Trigger text extraction and NLP entity/event extraction pipeline.
    Authorized for investigators and administrators.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    service = EvidenceService(db)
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

    extraction = db.execute(
        select(EvidenceExtraction).where(EvidenceExtraction.evidence_id == evidence.id)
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
        "created_at": extraction.created_at,
    }


@router.get("/evidence/{evidence_id}/download")
def download_evidence(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """
    Authorized evidence file download.
    Admins and investigators have download access; viewers only if granted.
    """
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)

    file_path = settings.evidence_storage_path / evidence.storage_key
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File missing from storage.")

    return FileResponse(
        path=str(file_path),
        filename=evidence.original_name,
        media_type=evidence.media_type,
    )
