"""
Timeline Engine Service for Digital Evidence.

Handles:
- Chronological sorting (UTC normalized dates).
- Preserves undated events without arbitrary timestamps.
- Multi-dimensional filtering (date ranges, event types, entities, evidence sources, review status).
- Candidate duplicate and conflict detection across competing accounts.
"""

import difflib
import uuid
from typing import Any

from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    ApprovalStatus,
    Event,
    EventComment,
    EventEntity,
    EventSource,
    EventStar,
    EventTime,
    ReviewStatus,
)
from app.schemas.events import TimelineFilters


class TimelineService:
    """Orchestrates event ordering, uncertainty preservation, and duplicate/conflict detection."""

    def __init__(self, db: Session):
        self.db = db

    def get_timeline(
        self,
        case_id: uuid.UUID,
        filters: TimelineFilters,
        viewer_id: uuid.UUID | None = None,
        starred_only: bool = False,
    ) -> dict[str, Any]:
        """
        Query, filter, and organize events into a chronological timeline with
        computed duplicate and conflict markers.
        """
        conditions = [Event.case_id == case_id]

        # 1. Filter by review status
        if filters.review_status:
            try:
                status_enum = ReviewStatus(filters.review_status)
                conditions.append(Event.review_status == status_enum)
            except ValueError:
                pass

        if filters.approval_status:
            try:
                approval_enum = ApprovalStatus(filters.approval_status)
                conditions.append(Event.approval_status == approval_enum)
            except ValueError:
                pass

        # 2. Filter by event types
        if filters.event_types:
            conditions.append(Event.event_type.in_(filters.event_types))

        # 3. Filter by search query
        if filters.search_query and filters.search_query.strip():
            sq = f"%{filters.search_query.strip()}%"
            conditions.append(
                or_(
                    Event.description.ilike(sq),
                    Event.id.in_(
                        select(EventSource.event_id).where(EventSource.source_quote.ilike(sq))
                    ),
                )
            )
        if filters.entity_ids:
            conditions.append(Event.entity_links.any(EventEntity.entity_id.in_(filters.entity_ids)))
        if filters.evidence_ids:
            conditions.append(Event.sources.any(EventSource.evidence_id.in_(filters.evidence_ids)))
        if filters.date_from:
            conditions.append(Event.times.any(EventTime.normalized_start >= filters.date_from))
        if filters.date_to:
            conditions.append(Event.times.any(EventTime.normalized_start <= filters.date_to))
        if starred_only:
            conditions.append(
                Event.id.in_(select(EventStar.event_id).where(EventStar.user_id == viewer_id))
                if viewer_id
                else false()
            )

        total = self.db.execute(select(func.count(Event.id)).where(*conditions)).scalar_one()
        dated_condition = Event.times.any(EventTime.normalized_start.is_not(None))
        total_dated = self.db.execute(
            select(func.count(Event.id)).where(*conditions, dated_condition)
        ).scalar_one()

        normalized_start = (
            select(func.min(EventTime.normalized_start))
            .where(EventTime.event_id == Event.id)
            .correlate(Event)
            .scalar_subquery()
        )
        start_idx = (filters.page - 1) * filters.page_size
        query = (
            select(Event)
            .where(*conditions)
            .options(
                selectinload(Event.times),
                selectinload(Event.sources),
                selectinload(Event.entity_links).selectinload(EventEntity.entity),
            )
            .order_by(normalized_start.asc().nulls_last(), Event.created_at.asc())
            .offset(start_idx)
            .limit(filters.page_size)
        )
        paged_events = list(self.db.execute(query).scalars().all())

        # Per-user stars and comment counts for only the bounded result page.
        page_ids = [event.id for event in paged_events]
        starred_ids: set = set()
        comment_counts: dict = {}
        if page_ids:
            if viewer_id:
                starred_ids = set(
                    self.db.execute(
                        select(EventStar.event_id).where(
                            EventStar.user_id == viewer_id,
                            EventStar.event_id.in_(page_ids),
                        )
                    )
                    .scalars()
                    .all()
                )
            rows = self.db.execute(
                select(EventComment.event_id, func.count(EventComment.id))
                .where(EventComment.event_id.in_(page_ids))
                .group_by(EventComment.event_id)
            ).all()
            comment_counts = {row[0]: row[1] for row in rows}

        # Candidate analysis is bounded by page_size (max 200), rather than
        # quadratic work over an unbounded case timeline.
        duplicate_pairs, conflicts = self._detect_duplicates_and_conflicts(paged_events)

        # 8. Transform to response dicts
        result_items = []
        for ev in paged_events:
            ev_id_str = str(ev.id)
            ev_dict = {
                "id": ev.id,
                "case_id": ev.case_id,
                "event_type": ev.event_type,
                "description": ev.description,
                "review_status": ev.review_status.value,
                "approval_status": ev.approval_status.value,
                "confidence": round(ev.confidence, 3),
                "is_inferred": ev.is_inferred,
                "reviewed_by": ev.reviewed_by,
                "reviewed_at": ev.reviewed_at,
                "review_comment": ev.review_comment,
                "approved_by": ev.approved_by,
                "approved_at": ev.approved_at,
                "approval_comment": ev.approval_comment,
                "extraction_method": ev.extraction_method,
                "extraction_version": ev.extraction_version,
                "created_at": ev.created_at,
                "updated_at": ev.updated_at,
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
                    for t in ev.times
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
                    for s in ev.sources
                ],
                "entities": [
                    {
                        "entity_id": link.entity.id,
                        "entity_type": link.entity.entity_type,
                        "canonical_label": link.entity.canonical_label,
                        "relationship": link.relationship_label,
                    }
                    for link in ev.entity_links
                    if link.entity
                ],
                "starred": ev.id in starred_ids,
                "comment_count": comment_counts.get(ev.id, 0),
                "has_conflict": ev_id_str in conflicts,
                "conflict_details": conflicts.get(ev_id_str),
                "potential_duplicate_of": duplicate_pairs.get(ev_id_str),
            }
            result_items.append(ev_dict)

        return {
            "events": result_items,
            "total": total,
            "page": filters.page,
            "page_size": filters.page_size,
            "total_dated": total_dated,
            "total_undated": total - total_dated,
        }

    def _detect_duplicates_and_conflicts(
        self, events: list[Event]
    ) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
        """
        Identify:
        1. Duplicate pairs: events within 2 hours of each other with >= 65% text similarity.
        2. Conflicts: events with competing or contradictory statements about the same entity.
        """
        duplicates: dict[str, list[str]] = {}
        conflicts: dict[str, list[str]] = {}

        n = len(events)
        for i in range(n):
            ev1 = events[i]
            t1 = (
                ev1.times[0].normalized_start
                if ev1.times and ev1.times[0].normalized_start
                else None
            )

            for j in range(i + 1, n):
                ev2 = events[j]
                t2 = (
                    ev2.times[0].normalized_start
                    if ev2.times and ev2.times[0].normalized_start
                    else None
                )

                # Lexical similarity of description
                sim = difflib.SequenceMatcher(
                    None, ev1.description.lower(), ev2.description.lower()
                ).ratio()

                # If both are dated and within 2 hours
                if t1 and t2:
                    delta_seconds = abs((t1 - t2).total_seconds())
                    if delta_seconds <= 7200 and sim >= 0.65:
                        duplicates.setdefault(str(ev1.id), []).append(str(ev2.id))
                        duplicates.setdefault(str(ev2.id), []).append(str(ev1.id))

                # Check for entity conflict (competing accounts)
                # If both mention the same person but have differing actions at same time
                ent1_people = {
                    link.entity.canonical_label.lower()
                    for link in ev1.entity_links
                    if link.entity and link.entity.entity_type == "PERSON"
                }
                ent2_people = {
                    link.entity.canonical_label.lower()
                    for link in ev2.entity_links
                    if link.entity and link.entity.entity_type == "PERSON"
                }
                shared_people = ent1_people.intersection(ent2_people)

                if shared_people and t1 and t2:
                    # Same person, exact same time (within 15 minutes), but different sources and different event types
                    delta = abs((t1 - t2).total_seconds())
                    if delta <= 900 and ev1.event_type != ev2.event_type:
                        c_msg = f"Competing statement regarding {list(shared_people)[0]}: '{ev1.event_type}' vs '{ev2.event_type}'"
                        conflicts.setdefault(str(ev1.id), []).append(c_msg)
                        conflicts.setdefault(str(ev2.id), []).append(c_msg)

        return duplicates, conflicts
