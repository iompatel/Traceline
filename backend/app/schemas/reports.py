"""
Pydantic schemas for audit logs and report exports.
"""

import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_name: str | None = None
    action: str
    resource_type: str
    resource_id: uuid.UUID | None
    before_json: dict | None
    after_json: dict | None
    ip_address: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    logs: list[AuditLogResponse]
    total: int


class ReportGenerateRequest(BaseModel):
    format: str = Field(pattern="^(pdf|csv|json)$")
    include_sources: bool = True
    include_review_status: bool = True
    approved_only: bool = False
    date_from: datetime | None = None
    date_to: datetime | None = None

    @field_validator("date_from", "date_to", mode="after")
    @classmethod
    def _utc_boundary(cls, v: datetime | None) -> datetime | None:
        # Event times are stored tz-aware; naive client input is interpreted as UTC
        # so comparisons never raise TypeError.
        if v is not None and v.tzinfo is None:
            return v.replace(tzinfo=UTC)
        return v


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
