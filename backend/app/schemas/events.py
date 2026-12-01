"""
Pydantic schemas for events, timeline, and review operations.
"""

import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator

# ── Event source ─────────────────────────────────────────────────


class EventSourceResponse(BaseModel):
    id: uuid.UUID
    evidence_id: uuid.UUID
    page_number: int | None
    message_identifier: str | None
    start_offset: int | None
    end_offset: int | None
    source_quote: str

    model_config = {"from_attributes": True}


# ── Review ───────────────────────────────────────────────────────


class ReviewRequest(BaseModel):
    action: str = Field(pattern="^(accept|reject|correct)$")
    comment: str | None = Field(None, max_length=2000)
    corrected_description: str | None = Field(None, min_length=1, max_length=2000)


class ReviewResponse(BaseModel):
    event_id: uuid.UUID
    review_status: str
    reviewed_by: uuid.UUID
    reviewed_at: datetime
    comment: str | None
    approval_status: str = "not_ready"


class ApprovalRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject|request_changes)$")
    comment: str | None = Field(None, max_length=2000)


class ApprovalResponse(BaseModel):
    event_id: uuid.UUID
    approval_status: str
    approved_by: uuid.UUID
    approved_at: datetime
    comment: str | None


class EventUpdateRequest(BaseModel):
    description: str | None = Field(None, min_length=1, max_length=2000)
    event_type: str | None = Field(
        None,
        pattern="^(communication|financial|cyber_access|meeting|incident|observation|general)$",
    )


class ManualEventCreateRequest(BaseModel):
    """Investigator-recorded event not extracted from any evidence file."""

    description: str = Field(min_length=3, max_length=2000)
    event_type: str = Field(
        default="general",
        pattern="^(communication|financial|cyber_access|meeting|incident|observation|general)$",
    )
    occurred_at: datetime | None = None

    @field_validator("occurred_at", mode="after")
    @classmethod
    def _utc_boundary(cls, v: datetime | None) -> datetime | None:
        return _coerce_naive_to_utc(v)


# ── Timeline filters ────────────────────────────────────────────


def _coerce_naive_to_utc(v: datetime | None) -> datetime | None:
    """Boundaries are stored tz-aware in Postgres; assume UTC for naive client input."""
    if v is not None and v.tzinfo is None:
        return v.replace(tzinfo=UTC)
    return v


class TimelineFilters(BaseModel):
    date_from: datetime | None = None
    date_to: datetime | None = None
    event_types: list[str] | None = None
    entity_ids: list[uuid.UUID] | None = None
    evidence_ids: list[uuid.UUID] | None = None
    review_status: str | None = None
    approval_status: str | None = None
    search_query: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)

    @field_validator("date_from", "date_to", mode="after")
    @classmethod
    def _utc_boundary(cls, v: datetime | None) -> datetime | None:
        return _coerce_naive_to_utc(v)
