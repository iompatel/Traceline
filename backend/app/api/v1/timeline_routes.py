"""
Timeline Explorer and Event Review API Routes.
"""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.db.models import (
    ApprovalStatus,
    Entity,
    Event,
    EventComment,
    EventEntity,
    EventSource,
    EventStar,
    EventTime,
    ReviewStatus,
    TemporalPrecision,
    User,
)
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import CurrentUser, require_case_access, require_role
from app.modules.notifications.service import NotificationService
from app.modules.review.service import ReviewService
from app.modules.timeline.service import TimelineService
from app.schemas.events import (
    ApprovalRequest,
    ApprovalResponse,
    EventSourceResponse,
    EventUpdateRequest,
    ManualEventCreateRequest,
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
    review_status: str | None = Query(None, pattern="^(pending|accepted|rejected|corrected)$"),
    approval_status: str | None = Query(
        None, pattern="^(not_ready|pending|approved|rejected|changes_requested)$"
    ),
    q: str | None = Query(None, max_length=500),
    starred_only: bool = Query(False),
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
        approval_status=approval_status,
        search_query=q,
        page=page,
        page_size=page_size,
    )

    service = TimelineService(db)
    return service.get_timeline(
        case_id, filters, viewer_id=current_user.id, starred_only=starred_only
    )


class CommentCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.post("/events/{event_id}/star")
def toggle_event_star(
    event_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator", "reviewer", "approver")),
    db: Session = Depends(get_db),
):
    """Star or unstar an event (per-user key-finding bookmark). Viewers are read-only."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(
        event.case_id,
        current_user,
        db,
        allowed_membership_roles=(
            "lead_investigator",
            "investigator",
            "reviewer",
            "approver",
        ),
    )

    existing = db.execute(
        select(EventStar).where(
            EventStar.user_id == current_user.id, EventStar.event_id == event_id
        )
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        starred = False
    else:
        db.add(EventStar(user_id=current_user.id, event_id=event_id))
        starred = True
    AuditService(db).log(
        actor_id=current_user.id,
        action="star_event" if starred else "unstar_event",
        resource_type="event",
        resource_id=event.id,
        case_id=event.case_id,
        after={"starred": starred},
    )
    db.commit()
    return {"event_id": event_id, "starred": starred}


@router.get("/events/{event_id}/comments")
def list_event_comments(
    event_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Investigator annotation thread for one event."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(event.case_id, current_user, db)

    comments = (
        db.execute(
            select(EventComment)
            .where(EventComment.event_id == event_id)
            .order_by(EventComment.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": c.id,
            "author": c.author.full_name if c.author else "Removed user",
            "body": c.body,
            "created_at": c.created_at,
        }
        for c in comments
    ]


@router.post("/events/{event_id}/comments", status_code=status.HTTP_201_CREATED)
def add_event_comment(
    event_id: uuid.UUID,
    body: CommentCreateRequest,
    current_user: User = Depends(require_role("admin", "investigator", "reviewer", "approver")),
    db: Session = Depends(get_db),
):
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(
        event.case_id,
        current_user,
        db,
        allowed_membership_roles=(
            "lead_investigator",
            "investigator",
            "reviewer",
            "approver",
        ),
    )

    comment = EventComment(event_id=event_id, author_id=current_user.id, body=body.body.strip())
    db.add(comment)
    db.flush()
    NotificationService(db).notify_case_members(
        event.case_id,
        current_user.id,
        title="New event discussion note",
        message=(f"{current_user.full_name} commented on an event: '{event.description[:70]}'"),
        type="info",
    )
    AuditService(db).log(
        actor_id=current_user.id,
        action="add_event_comment",
        resource_type="event_comment",
        resource_id=comment.id,
        case_id=event.case_id,
        after={"event_id": str(event.id)},
    )
    db.commit()
    db.refresh(comment)
    return {
        "id": comment.id,
        "author": current_user.full_name,
        "body": comment.body,
        "created_at": comment.created_at,
    }


@router.get("/cases/{case_id}/histogram")
def case_histogram(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    bucket: str = Query("day", pattern="^(day|month)$"),
):
    """
    Event density over time — how many events fall in each day/month bucket,
    plus the undated count. The standard orientation view of forensic
    timeline tools (as in Timesketch aggregations).
    """
    require_case_access(case_id, current_user, db)

    label_format = "YYYY-MM" if bucket == "month" else "YYYY-MM-DD"
    bucket_label = func.to_char(func.date_trunc(bucket, EventTime.normalized_start), label_format)
    rows = db.execute(
        select(bucket_label, func.count(func.distinct(Event.id)))
        .join(EventTime, EventTime.event_id == Event.id)
        .where(
            Event.case_id == case_id,
            EventTime.normalized_start.is_not(None),
        )
        .group_by(bucket_label)
        .order_by(bucket_label)
    ).all()
    total = db.execute(select(func.count(Event.id)).where(Event.case_id == case_id)).scalar_one()
    dated = db.execute(
        select(func.count(Event.id)).where(
            Event.case_id == case_id,
            Event.times.any(EventTime.normalized_start.is_not(None)),
        )
    ).scalar_one()

    return {
        "bucket": bucket,
        "buckets": [{"key": key, "count": count} for key, count in rows],
        "undated": total - dated,
        "total": total,
    }


@router.post("/cases/{case_id}/events", status_code=status.HTTP_201_CREATED)
def create_manual_event(
    case_id: uuid.UUID,
    body: ManualEventCreateRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """
    Record an investigator-entered event directly on the case timeline.
    Manual events carry no evidence source (extraction_method='manual_entry'),
    remain pending for independent review, and are audit-logged.
    """
    from app.db.models import Case

    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator"),
    )
    occurred = body.occurred_at
    event = Event(
        case_id=case_id,
        event_type=(body.event_type or "general").strip() or "general",
        description=body.description.strip(),
        review_status=ReviewStatus.pending,
        extraction_method="manual_entry",
        extraction_version="1.0",
        confidence=1.0,
        is_inferred=False,
        approval_status=ApprovalStatus.not_ready,
    )
    db.add(event)
    db.flush()

    event_time = EventTime(
        event_id=event.id,
        original_time_expression=(
            f"Manually recorded: {occurred.isoformat()}"
            if occurred
            else "Manually recorded (no timestamp specified)"
        ),
        normalized_start=occurred,
        normalized_end=occurred,
        timezone="UTC" if occurred else None,
        precision=TemporalPrecision.exact if occurred else TemporalPrecision.unknown,
        normalization_status="resolved_manual" if occurred else "manual_unspecified",
    )
    db.add(event_time)

    NotificationService(db).notify_case_members(
        case_id,
        current_user.id,
        title="Manual event recorded",
        message=f'{current_user.full_name} recorded: "{event.description[:90]}"',
        type="info",
    )

    AuditService(db).log(
        actor_id=current_user.id,
        action="create_manual_event",
        resource_type="event",
        resource_id=event.id,
        case_id=case_id,
        after={
            "description": event.description,
            "event_type": event.event_type,
            "occurred_at": occurred.isoformat() if occurred else None,
            "recorded_by": current_user.full_name,
        },
    )
    db.commit()
    db.refresh(event)

    return {
        "id": event.id,
        "case_id": event.case_id,
        "event_type": event.event_type,
        "description": event.description,
        "review_status": event.review_status.value,
        "approval_status": event.approval_status.value,
        "confidence": event.confidence,
        "is_inferred": event.is_inferred,
        "extraction_method": event.extraction_method,
        "extraction_version": event.extraction_version,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
        "times": [
            {
                "id": event_time.id,
                "original_time_expression": event_time.original_time_expression,
                "normalized_start": event_time.normalized_start,
                "normalized_end": event_time.normalized_end,
                "timezone": event_time.timezone,
                "precision": event_time.precision.value,
                "normalization_status": event_time.normalization_status,
            }
        ],
        "sources": [],
        "entities": [],
    }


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
        "approval_status": event.approval_status.value,
        "confidence": event.confidence,
        "is_inferred": event.is_inferred,
        "reviewed_by": event.reviewed_by,
        "reviewed_at": event.reviewed_at,
        "review_comment": event.review_comment,
        "approved_by": event.approved_by,
        "approved_at": event.approved_at,
        "approval_comment": event.approval_comment,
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
                "entity_id": link.entity.id,
                "entity_type": link.entity.entity_type,
                "canonical_label": link.entity.canonical_label,
                "relationship": link.relationship_label,
            }
            for link in event.entity_links
            if link.entity
        ],
    }


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Permanently remove an event from the timeline (admin only).
    Reviewers should use the reject action; hard deletion is reserved for
    administrators and is audit-logged with a before-snapshot.
    """
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(event.case_id, current_user, db)

    NotificationService(db).notify_case_members(
        event.case_id,
        current_user.id,
        title="Event deleted",
        message=f'An event was removed from the timeline by {current_user.full_name}: "{event.description[:90]}"',
        type="warning",
    )
    AuditService(db).log(
        actor_id=current_user.id,
        action="delete_event",
        resource_type="event",
        resource_id=event.id,
        case_id=event.case_id,
        before={
            "description": event.description,
            "event_type": event.event_type,
            "review_status": event.review_status.value,
        },
    )

    from sqlalchemy import delete as sa_delete

    db.execute(sa_delete(EventEntity).where(EventEntity.event_id == event_id))
    db.execute(sa_delete(EventTime).where(EventTime.event_id == event_id))
    db.execute(sa_delete(EventSource).where(EventSource.event_id == event_id))
    db.delete(event)
    db.commit()
    return None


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

    sources = (
        db.execute(select(EventSource).where(EventSource.event_id == event_id)).scalars().all()
    )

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
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """Update an investigation event; finalized events must first be reopened."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(
        event.case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator"),
    )
    if event.approval_status in {ApprovalStatus.approved, ApprovalStatus.rejected}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Finalized events must be reopened by an approver before editing.",
        )

    before_state = {
        "description": event.description,
        "event_type": event.event_type,
        "review_status": event.review_status.value,
    }

    if body.description is not None:
        event.description = body.description.strip()
    if body.event_type is not None:
        event.event_type = body.event_type.strip()

    event.updated_at = datetime.now(UTC)
    event.review_status = ReviewStatus.pending
    event.approval_status = ApprovalStatus.not_ready
    event.reviewed_by = None
    event.reviewed_at = None
    event.review_comment = None
    event.approved_by = None
    event.approved_at = None
    event.approval_comment = None

    NotificationService(db).notify_case_members(
        event.case_id,
        current_user.id,
        title="Event updated",
        message=f'An event was edited by {current_user.full_name}: "{event.description[:90]}"',
        type="info",
    )
    AuditService(db).log(
        actor_id=current_user.id,
        action="update_event",
        resource_type="event",
        resource_id=event.id,
        case_id=event.case_id,
        before=before_state,
        after={
            "description": event.description,
            "event_type": event.event_type,
            "review_status": event.review_status.value,
        },
    )
    db.commit()
    db.refresh(event)
    return {"message": "Event updated successfully", "id": event.id}


@router.post("/events/{event_id}/review", response_model=ReviewResponse)
def review_event(
    event_id: uuid.UUID,
    body: ReviewRequest,
    current_user: User = Depends(require_role("admin", "reviewer")),
    db: Session = Depends(get_db),
):
    """
    Accept, reject, or correct a candidate event.
    Records reviewer identity, action, and before/after values in audit history.
    """
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(
        event.case_id,
        current_user,
        db,
        allowed_membership_roles=("reviewer",),
    )

    service = ReviewService(db)
    updated_event = service.review_event(event_id, current_user, body)

    return ReviewResponse(
        event_id=updated_event.id,
        review_status=updated_event.review_status.value,
        reviewed_by=current_user.id,
        reviewed_at=updated_event.updated_at,
        comment=body.comment,
        approval_status=updated_event.approval_status.value,
    )


@router.post("/events/{event_id}/approval", response_model=ApprovalResponse)
def approve_event(
    event_id: uuid.UUID,
    body: ApprovalRequest,
    current_user: User = Depends(require_role("admin", "approver")),
    db: Session = Depends(get_db),
):
    """Apply the final case-supervisor decision after reviewer verification."""
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    require_case_access(
        event.case_id,
        current_user,
        db,
        allowed_membership_roles=("approver",),
    )
    updated = ReviewService(db).approve_event(event_id, current_user, body)
    return ApprovalResponse(
        event_id=updated.id,
        approval_status=updated.approval_status.value,
        approved_by=current_user.id,
        approved_at=updated.approved_at or updated.updated_at,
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

    entities = (
        db.execute(select(Entity).where(Entity.case_id == case_id).order_by(Entity.canonical_label))
        .scalars()
        .all()
    )

    return [
        {
            "id": e.id,
            "entity_type": e.entity_type,
            "canonical_label": e.canonical_label,
            "metadata": e.metadata_,
        }
        for e in entities
    ]
