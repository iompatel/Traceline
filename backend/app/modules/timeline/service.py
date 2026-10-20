"""
Timeline Engine Service for Digital Evidence.

Handles:
- Chronological sorting (UTC normalized dates).
- Preserves undated events without arbitrary timestamps.
- Multi-dimensional filtering (date ranges, event types, entities, evidence sources, review status).
- Candidate duplicate and conflict detection across competing accounts.
"""

from datetime import datetime, timezone
import difflib
from typing import Any
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Entity,
    Event,
    EventEntity,
    EventSource,
    EventTime,
    EvidenceFile,
    ReviewStatus,
    TemporalPrecision,
)
from app.schemas.events import EventResponse, TimelineFilters


class TimelineService:
    """Orchestrates event ordering, uncertainty preservation, and duplicate/conflict detection."""

    def __init__(self, db: Session):
        self.db = db

    def get_timeline(
        self,
        case_id: uuid.UUID,
        filters: TimelineFilters,
    ) -> dict[str, Any]:
        """
        Query, filter, and organize events into a chronological timeline with
        computed duplicate and conflict markers.
        """
        query = (
            select(Event)
            .where(Event.case_id == case_id)
            .options(
                selectinload(Event.times),
                selectinload(Event.sources),
                selectinload(Event.entity_links).selectinload(EventEntity.entity),
            )
        )

        # 1. Filter by review status
        if filters.review_status:
            try:
                status_enum = ReviewStatus(filters.review_status)
                query = query.where(Event.review_status == status_enum)
            except ValueError:
                pass

        # 2. Filter by event types
        if filters.event_types:
            query = query.where(Event.event_type.in_(filters.event_types))

        # 3. Filter by search query
        if filters.search_query and filters.search_query.strip():
            sq = f"%{filters.search_query.strip()}%"
            query = query.where(
                or_(
                    Event.description.ilike(sq),
                    Event.id.in_(
                        select(EventSource.event_id).where(EventSource.source_quote.ilike(sq))
                    ),
                )
            )

        events = self.db.execute(query).scalars().all()

        # 4. Filter by date range and entity in Python for complex join constraints
        filtered_events: list[Event] = []
        for ev in events:
            # Check entity filter
            if filters.entity_ids:
                event_ent_ids = {link.entity_id for link in ev.entity_links}
                if not any(eid in event_ent_ids for eid in filters.entity_ids):
                    continue

            # Check evidence filter
            if filters.evidence_ids:
                event_ev_ids = {src.evidence_id for src in ev.sources}
                if not any(ev_id in event_ev_ids for ev_id in filters.evidence_ids):
                    continue

            # Check temporal filter
            if filters.date_from or filters.date_to:
                ev_time = ev.times[0] if ev.times else None
                if not ev_time or not ev_time.normalized_start:
                    continue
                if filters.date_from and ev_time.normalized_start < filters.date_from:
                    continue
                if filters.date_to and ev_time.normalized_start > filters.date_to:
                    continue

            filtered_events.append(ev)

        # 5. Chronological Sorting:
        # - Events with normalized_start are sorted chronologically.
        # - Events without normalized_start (undated) appear at the end, sorted by created_at.
        dated_events: list[Event] = []
        undated_events: list[Event] = []

        for ev in filtered_events:
            t_obj = ev.times[0] if ev.times else None
            if t_obj and t_obj.normalized_start:
                dated_events.append(ev)
            else:
                undated_events.append(ev)

        dated_events.sort(key=lambda x: x.times[0].normalized_start)
        undated_events.sort(key=lambda x: x.created_at)

        sorted_events = dated_events + undated_events

        # 6. Apply pagination
        total = len(sorted_events)
        start_idx = (filters.page - 1) * filters.page_size
        end_idx = start_idx + filters.page_size
        paged_events = sorted_events[start_idx:end_idx]

        # 7. Candidate Duplicate and Conflict Analysis
        duplicate_pairs, conflicts = self._detect_duplicates_and_conflicts(sorted_events)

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
                        "entity_id": l.entity.id,
                        "entity_type": l.entity.entity_type,
                        "canonical_label": l.entity.canonical_label,
                        "relationship": l.relationship_label,
                    }
                    for l in ev.entity_links if l.entity
                ],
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
            "total_dated": len(dated_events),
            "total_undated": len(undated_events),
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
            t1 = ev1.times[0].normalized_start if ev1.times and ev1.times[0].normalized_start else None

            for j in range(i + 1, n):
                ev2 = events[j]
                t2 = ev2.times[0].normalized_start if ev2.times and ev2.times[0].normalized_start else None

                # Lexical similarity of description
                sim = difflib.SequenceMatcher(None, ev1.description.lower(), ev2.description.lower()).ratio()

                # If both are dated and within 2 hours
                if t1 and t2:
                    delta_seconds = abs((t1 - t2).total_seconds())
                    if delta_seconds <= 7200 and sim >= 0.65:
                        duplicates.setdefault(str(ev1.id), []).append(str(ev2.id))
                        duplicates.setdefault(str(ev2.id), []).append(str(ev1.id))

                # Check for entity conflict (competing accounts)
                # If both mention the same person but have differing actions at same time
                ent1_people = {l.entity.canonical_label.lower() for l in ev1.entity_links if l.entity and l.entity.entity_type == "PERSON"}
                ent2_people = {l.entity.canonical_label.lower() for l in ev2.entity_links if l.entity and l.entity.entity_type == "PERSON"}
                shared_people = ent1_people.intersection(ent2_people)

                if shared_people and t1 and t2:
                    # Same person, exact same time (within 15 minutes), but different sources and different event types
                    delta = abs((t1 - t2).total_seconds())
                    if delta <= 900 and ev1.event_type != ev2.event_type:
                        c_msg = f"Competing statement regarding {list(shared_people)[0]}: '{ev1.event_type}' vs '{ev2.event_type}'"
                        conflicts.setdefault(str(ev1.id), []).append(c_msg)
                        conflicts.setdefault(str(ev2.id), []).append(c_msg)

        return duplicates, conflicts
