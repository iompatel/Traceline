"""
Pydantic schemas for events, timeline, and review operations.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# ── Event time ───────────────────────────────────────────────────

class EventTimeResponse(BaseModel):
    id: uuid.UUID
    original_time_expression: str
    normalized_start: datetime | None
    normalized_end: datetime | None
    timezone: str | None
    precision: str
    normalization_status: str

    model_config = {"from_attributes": True}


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


# ── Event entity ─────────────────────────────────────────────────

class EventEntityResponse(BaseModel):
    entity_id: uuid.UUID
    entity_type: str
    canonical_label: str
    relationship: str

    model_config = {"from_attributes": True}


# ── Event ────────────────────────────────────────────────────────

class EventResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    event_type: str
    description: str
    review_status: str
    extraction_method: str
    extraction_version: str
    times: list[EventTimeResponse]
    sources: list[EventSourceResponse]
    entities: list[EventEntityResponse]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    events: list[EventResponse]
    total: int


class EventUpdateRequest(BaseModel):
    description: str | None = Field(None, min_length=1)
    event_type: str | None = None


# ── Review ───────────────────────────────────────────────────────

class ReviewRequest(BaseModel):
    action: str = Field(pattern="^(accept|reject|correct)$")
    comment: str | None = None
    corrected_description: str | None = None


class ReviewResponse(BaseModel):
    event_id: uuid.UUID
    review_status: str
    reviewed_by: uuid.UUID
    reviewed_at: datetime
    comment: str | None


# ── Timeline filters ────────────────────────────────────────────

class TimelineFilters(BaseModel):
    date_from: datetime | None = None
    date_to: datetime | None = None
    event_types: list[str] | None = None
    entity_ids: list[uuid.UUID] | None = None
    evidence_ids: list[uuid.UUID] | None = None
    review_status: str | None = None
    search_query: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
