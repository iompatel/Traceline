"""Case-level aggregation of grounded NLP intelligence."""

import uuid
from collections import Counter, defaultdict
from itertools import combinations
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Case,
    CaseMembership,
    Entity,
    Event,
    EventEntity,
    EvidenceExtraction,
    EvidenceFile,
    ReviewStatus,
    User,
)
from app.modules.nlp.document_analysis import DocumentAnalyzer
from app.modules.timeline.service import TimelineService


class CaseInsightService:
    """Build an explainable case briefing from persisted evidence and events."""

    def __init__(self, db: Session):
        self.db = db
        self.document_analyzer = DocumentAnalyzer()

    def get_case_insights(self, case_id: uuid.UUID) -> dict[str, Any]:
        case = self.db.get(Case, case_id)
        if not case:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

        extraction_rows = self.db.execute(
            select(EvidenceExtraction, EvidenceFile)
            .join(EvidenceFile, EvidenceFile.id == EvidenceExtraction.evidence_id)
            .where(EvidenceFile.case_id == case_id)
            .order_by(EvidenceFile.uploaded_at)
        ).all()
        events = list(
            self.db.execute(
                select(Event)
                .where(Event.case_id == case_id)
                .options(
                    selectinload(Event.times),
                    selectinload(Event.sources),
                    selectinload(Event.entity_links).selectinload(EventEntity.entity),
                )
            )
            .scalars()
            .all()
        )
        entities = list(
            self.db.execute(
                select(Entity).where(Entity.case_id == case_id).order_by(Entity.canonical_label)
            )
            .scalars()
            .all()
        )

        documents: list[dict[str, Any]] = []
        keyword_scores: defaultdict[str, float] = defaultdict(float)
        keyword_documents: Counter[str] = Counter()
        language_counts: Counter[str] = Counter()
        document_types: Counter[str] = Counter()
        signal_counts: Counter[str] = Counter()
        summaries: list[dict[str, Any]] = []

        for extraction, evidence in extraction_rows:
            metadata = extraction.nlp_metadata or self.document_analyzer.analyze(
                extraction.raw_text or "",
                filename=evidence.original_name,
                media_type=evidence.media_type,
            )
            language = metadata.get("language", {})
            document_type = metadata.get("document_type", {})
            language_code = str(language.get("code", "unknown"))
            type_label = str(document_type.get("label", "general_document"))
            language_counts[language_code] += 1
            document_types[type_label] += 1

            seen_terms: set[str] = set()
            for keyword in metadata.get("keywords", []):
                term = str(keyword.get("term", ""))
                if not term:
                    continue
                keyword_scores[term] += float(keyword.get("score", 0))
                if term not in seen_terms:
                    keyword_documents[term] += 1
                    seen_terms.add(term)
            for signal in metadata.get("review_signals", []):
                signal_counts[str(signal.get("signal", "unknown"))] += int(signal.get("count", 0))
            for sentence in metadata.get("summary", []):
                summaries.append(
                    {
                        "evidence_id": evidence.id,
                        "original_name": evidence.original_name,
                        "quote": sentence.get("quote", ""),
                        "start_offset": sentence.get("start_offset"),
                        "end_offset": sentence.get("end_offset"),
                        "score": float(sentence.get("score", 0)),
                    }
                )
            documents.append(
                {
                    "evidence_id": evidence.id,
                    "original_name": evidence.original_name,
                    "language": language,
                    "document_type": document_type,
                    "tone": metadata.get("tone"),
                    "keywords": metadata.get("keywords", [])[:8],
                    "review_signals": metadata.get("review_signals", []),
                    "text_quality": metadata.get("text_quality"),
                }
            )

        summaries.sort(key=lambda item: (-item["score"], item["original_name"]))
        top_keywords = sorted(
            keyword_scores,
            key=lambda term: (-keyword_scores[term], -keyword_documents[term], term),
        )[:20]

        event_types = Counter(event.event_type for event in events)
        review_counts = Counter(event.review_status.value for event in events)
        approval_counts = Counter(event.approval_status.value for event in events)
        precision_counts = Counter(
            event.times[0].precision.value if event.times else "unknown" for event in events
        )
        dated_events = [
            event for event in events if event.times and event.times[0].normalized_start
        ]
        after_hours = [
            event
            for event in dated_events
            if event.times[0].normalized_start
            and event.times[0].normalized_start.hour in {0, 1, 2, 3, 4, 5}
        ]
        average_confidence = (
            sum(event.confidence for event in events) / len(events) if events else 0.0
        )

        duplicate_pairs, conflicts = TimelineService(self.db)._detect_duplicates_and_conflicts(
            events[:500]
        )
        conflict_messages = sorted(
            {message for messages in conflicts.values() for message in messages}
        )
        duplicate_pair_count = sum(len(matches) for matches in duplicate_pairs.values()) // 2

        edges: Counter[tuple[str, str]] = Counter()
        for event in events:
            labels = sorted(
                {
                    link.entity.canonical_label
                    for link in event.entity_links
                    if link.entity is not None
                }
            )
            for left, right in combinations(labels[:12], 2):
                edges[(left, right)] += 1

        team_rows = self.db.execute(
            select(CaseMembership, User)
            .join(User, User.id == CaseMembership.user_id)
            .where(CaseMembership.case_id == case_id)
            .order_by(CaseMembership.membership_role, User.full_name)
        ).all()
        team = [
            {
                "user_id": user.id,
                "name": user.full_name,
                "email": user.email,
                "case_role": membership.membership_role,
            }
            for membership, user in team_rows
        ]

        failed_evidence = (
            self.db.execute(
                select(EvidenceFile.id).where(
                    EvidenceFile.case_id == case_id,
                    EvidenceFile.ingestion_status == "failed",
                )
            )
            .scalars()
            .all()
        )
        return {
            "case": {
                "id": case.id,
                "case_number": case.case_number,
                "title": case.title,
                "status": case.status.value,
            },
            "workflow": {
                "team": team,
                "lead_investigators": [
                    member for member in team if member["case_role"] == "lead_investigator"
                ],
                "reviewers": [member for member in team if member["case_role"] == "reviewer"],
                "approvers": [member for member in team if member["case_role"] == "approver"],
                "review_counts": dict(review_counts),
                "approval_counts": dict(approval_counts),
            },
            "overview": {
                "evidence_files": len(documents),
                "events": len(events),
                "entities": len(entities),
                "dated_events": len(dated_events),
                "undated_events": len(events) - len(dated_events),
                "average_event_confidence": round(average_confidence, 3),
                "languages": dict(language_counts),
                "document_types": dict(document_types),
            },
            "grounded_summary": summaries[:8],
            "keywords": [
                {
                    "term": term,
                    "score": round(keyword_scores[term], 3),
                    "document_count": keyword_documents[term],
                }
                for term in top_keywords
            ],
            "review_signals": [
                {"signal": signal, "count": count} for signal, count in signal_counts.most_common()
            ],
            "event_patterns": {
                "event_types": dict(event_types),
                "temporal_precision": dict(precision_counts),
                "after_hours_utc_count": len(after_hours),
                "potential_duplicate_pairs": duplicate_pair_count,
                "potential_conflicts": conflict_messages[:50],
            },
            "entity_network": {
                "nodes": [
                    {
                        "id": entity.id,
                        "label": entity.canonical_label,
                        "type": entity.entity_type,
                        "mention_count": int((entity.metadata_ or {}).get("mention_count", 1)),
                        "aliases": (entity.metadata_ or {}).get("aliases", []),
                    }
                    for entity in sorted(
                        entities,
                        key=lambda item: -int((item.metadata_ or {}).get("mention_count", 1)),
                    )[:50]
                ],
                "edges": [
                    {"source": left, "target": right, "event_count": count}
                    for (left, right), count in edges.most_common(100)
                ],
            },
            "documents": documents,
            "data_quality": {
                "failed_evidence": len(failed_evidence),
                "unprocessed_evidence": max(0, len(case.evidence_files) - len(documents)),
                "undated_events": len(events) - len(dated_events),
                "low_confidence_events": sum(1 for event in events if event.confidence < 0.7),
                "pending_human_review": review_counts.get(ReviewStatus.pending.value, 0),
                "pending_final_approval": approval_counts.get("pending", 0),
            },
            "disclaimer": (
                "This briefing is extractive and heuristic. It organizes source-grounded "
                "review leads and does not determine authenticity, intent, guilt, or admissibility."
            ),
        }

    def get_evidence_insights(self, evidence_id: uuid.UUID) -> dict[str, Any]:
        row = self.db.execute(
            select(EvidenceExtraction, EvidenceFile)
            .join(EvidenceFile, EvidenceFile.id == EvidenceExtraction.evidence_id)
            .where(EvidenceFile.id == evidence_id)
            .order_by(EvidenceExtraction.created_at.desc())
            .limit(1)
        ).first()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No NLP analysis is available for this evidence.",
            )
        extraction, evidence = row
        metadata = extraction.nlp_metadata or self.document_analyzer.analyze(
            extraction.raw_text or "",
            filename=evidence.original_name,
            media_type=evidence.media_type,
        )
        return {
            "evidence_id": evidence.id,
            "original_name": evidence.original_name,
            "analysis": metadata,
        }
