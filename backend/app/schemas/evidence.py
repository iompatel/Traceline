"""
Pydantic schemas for evidence management.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel


class EvidenceResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    original_name: str
    sha256: str
    media_type: str
    size_bytes: int
    ingestion_status: str
    uploaded_by: uuid.UUID
    uploaded_at: datetime

    model_config = {"from_attributes": True}


class EvidenceListResponse(BaseModel):
    evidence: list[EvidenceResponse]
    total: int


class EvidenceStatusResponse(BaseModel):
    id: uuid.UUID
    ingestion_status: str
    processing_jobs: list["ProcessingJobResponse"]

    model_config = {"from_attributes": True}


class ProcessingJobResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IntegrityCheckResponse(BaseModel):
    evidence_id: uuid.UUID
    original_name: str
    recorded_sha256: str
    current_sha256: str
    integrity_consistent: bool
    checked_at: datetime
    note: str
