"""
Pydantic schemas for audit logs and report exports.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: uuid.UUID | None
    before_json: dict | None
    after_json: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    logs: list[AuditLogResponse]
    total: int


class ReportGenerateRequest(BaseModel):
    format: str = Field(pattern="^(pdf|csv|json)$")
    include_sources: bool = True
    include_review_status: bool = True
    date_from: datetime | None = None
    date_to: datetime | None = None


class ReportExportResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    format: str
    report_hash: str | None
    generated_at: datetime

    model_config = {"from_attributes": True}


class ReportListResponse(BaseModel):
    reports: list[ReportExportResponse]
    total: int


# ── Common ───────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
