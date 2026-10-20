"""
Timeline Explorer and Event Review API Routes.
"""

from datetime import datetime
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.db.models import Entity, Event, EventEntity, EventSource, EventTime, User
from app.modules.auth.dependencies import CurrentUser, require_case_access, require_role
from app.modules.review.service import ReviewService
from app.modules.timeline.service import TimelineService
from app.schemas.events import (
    EventListResponse,
    EventResponse,
    EventSourceResponse,
    EventUpdateRequest,
    ReviewRequest,
    ReviewResponse,
    TimelineFilters,
)

router = APIRouter(tags=["Timeline & Events"])


@router.get("/cases/{case_id}/events")
def get_case_timeline(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    event_type: list[str] = Query(None),
    entity_id: list[uuid.UUID] = Query(None),
    evidence_id: list[uuid.UUID] = Query(None),
    review_status: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """
    Retrieve chronologically sorted events for a case with filtering and conflict detection.
    Requires case access.
    """
    require_case_access(case_id, current_user, db)

    filters = TimelineFilters(
        date_from=date_from,
        date_to=date_to,
        event_types=event_type,
        entity_ids=entity_id,
        evidence_ids=evidence_id,
        review_status=review_status,
        search_query=q,
        page=page,
        page_size=page_size,
    )

    service = TimelineService(db)
    return service.get_timeline(case_id, filters)


@router.get("/events/{event_id}")
def get_event_detail(
    event_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Retrieve details for a single event."""
    event = db.execute(
        select(Event)
        .where(Event.id == event_id)
        .options(
            selectinload(Event.times),
            selectinload(Event.sources),
            selectinload(Event.entity_links).selectinload(EventEntity.entity),
        )
    ).scalar_one_or_none()

    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")

    require_case_access(event.case_id, current_user, db)

    return {
        "id": event.id,
        "case_id": event.case_id,
        "event_type": event.event_type,
        "description": event.description,
        "review_status": event.review_status.value,
        "extraction_method": event.extraction_method,
        "extraction_version": event.extraction_version,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
        "times": [
            {
                "id": t.id,
                "original_time_expression": t.original_time_expression,
                "normalized_start": t.normalized_start,
                "normalized_end": t.normalized_end,
                "timezone": t.timezone,
                "precision": t.precision.value,
                "normalization_status": t.normalization_status,
            }
            for t in event.times
        ],
        "sources": [
            {
                "id": s.id,
                "evidence_id": s.evidence_id,
                "page_number": s.page_number,
                "message_identifier": s.message_identifier,
                "start_offset": s.start_offset,
                "end_offset": s.end_offset,
                "source_quote": s.source_quote,
            }
            for s in event.sources
        ],
        "entities": [
            {
                "entity_id": l.entity.id,
                "entity_type": l.entity.entity_type,
                "canonical_label": l.entity.canonical_label,
                "relationship": l.relationship_label,
            }
            for l in event.entity_links if l.entity
        ],
    }


@router.get("/events/{event_id}/sources", response_model=list[EventSourceResponse])
def get_event_sources(
    event_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Retrieve supporting quotations and offsets for an event."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(event.case_id, current_user, db)

    sources = db.execute(
        select(EventSource).where(EventSource.event_id == event_id)
    ).scalars().all()

    return [
        EventSourceResponse(
            id=s.id,
            evidence_id=s.evidence_id,
            page_number=s.page_number,
            message_identifier=s.message_identifier,
            start_offset=s.start_offset,
            end_offset=s.end_offset,
            source_quote=s.source_quote,
        )
        for s in sources
    ]


@router.patch("/events/{event_id}")
def update_event(
    event_id: uuid.UUID,
    body: EventUpdateRequest,
    current_user: User = Depends(require_role("admin", "investigator", "reviewer")),
    db: Session = Depends(get_db),
):
    """Update event description or type. Requires investigator, reviewer, or admin role."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(event.case_id, current_user, db)

    if body.description is not None:
        event.description = body.description.strip()
    if body.event_type is not None:
        event.event_type = body.event_type.strip()

    event.updated_at = datetime.now()
    db.commit()
    db.refresh(event)
    return {"message": "Event updated successfully", "id": event.id}


@router.post("/events/{event_id}/review", response_model=ReviewResponse)
def review_event(
    event_id: uuid.UUID,
    body: ReviewRequest,
    current_user: User = Depends(require_role("admin", "reviewer", "investigator")),
    db: Session = Depends(get_db),
):
    """
    Accept, reject, or correct a candidate event.
    Records reviewer identity, action, and before/after values in audit history.
    """
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(event.case_id, current_user, db)

    service = ReviewService(db)
    updated_event = service.review_event(event_id, current_user, body)

    return ReviewResponse(
        event_id=updated_event.id,
        review_status=updated_event.review_status.value,
        reviewed_by=current_user.id,
        reviewed_at=updated_event.updated_at,
        comment=body.comment,
    )


@router.get("/cases/{case_id}/entities")
def get_case_entities(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """List all entities discovered across case evidence."""
    require_case_access(case_id, current_user, db)

    entities = db.execute(
        select(Entity).where(Entity.case_id == case_id).order_by(Entity.canonical_label)
    ).scalars().all()

    return [
        {
            "id": e.id,
            "entity_type": e.entity_type,
            "canonical_label": e.canonical_label,
            "metadata": e.metadata_,
        }
        for e in entities
    ]
