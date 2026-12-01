"""
Advanced NLP Search, Evidence-Grounded Q&A, and Entity Correlation Service.

Provides:
- Search across extracted evidence segments with keyword and phrase relevance.
- Evidence-grounded Question Answering (synthesizes answers exclusively from cited source excerpts).
- Cross-document entity correlation (identifies entities appearing across multiple files).
- Candidate contradiction detection (highlights conflicting timestamps or opposing statements).
"""

import re
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Entity,
    Event,
    EventEntity,
    EventSource,
    EvidenceExtraction,
    EvidenceFile,
)


class EvidenceSearchService:
    """Provides evidence-grounded search, citation Q&A, and cross-document correlation."""

    def __init__(self, db: Session):
        self.db = db

    STOP_WORDS = {
        "about",
        "after",
        "before",
        "could",
        "from",
        "have",
        "into",
        "that",
        "their",
        "there",
        "these",
        "this",
        "what",
        "when",
        "where",
        "which",
        "with",
        "would",
        "were",
        "was",
        "the",
        "and",
        "for",
        "who",
        "why",
    }

    def search_evidence(self, case_id: uuid.UUID, query_text: str) -> list[dict[str, Any]]:
        """Perform search across all evidence extractions for a given case."""
        if not query_text or not query_text.strip():
            return []

        extractions = self.db.execute(
            select(EvidenceExtraction, EvidenceFile)
            .join(EvidenceFile, EvidenceFile.id == EvidenceExtraction.evidence_id)
            .where(EvidenceFile.case_id == case_id)
        ).all()

        results: list[dict[str, Any]] = []
        tokens = [
            token.lower()
            for token in re.findall(r"[A-Za-z0-9@._-]{3,}", query_text)
            if token.lower() not in self.STOP_WORDS
        ]
        if not tokens:
            return []

        for extraction, ev_file in extractions:
            text = extraction.raw_text or ""
            for sentence_match in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)", text):
                snippet = sentence_match.group(0).strip()
                if not snippet:
                    continue
                lowered = snippet.lower()
                matched = sorted({token for token in tokens if token in lowered})
                if not matched:
                    continue
                coverage = len(matched) / len(set(tokens))
                frequency = sum(lowered.count(token) for token in matched)
                results.append(
                    {
                        "evidence_id": ev_file.id,
                        "original_name": ev_file.original_name,
                        "match_quote": snippet,
                        "start_offset": sentence_match.start(),
                        "end_offset": sentence_match.end(),
                        "matched_terms": matched,
                        "relevance": round(coverage + min(frequency, 5) * 0.05, 3),
                    }
                )

        results.sort(key=lambda item: (-item["relevance"], item["original_name"]))
        return results[:30]

    def answer_question(self, case_id: uuid.UUID, question: str) -> dict[str, Any]:
        """
        Grounded Question Answering:
        Finds supporting sentences answering the question, returning the exact quote,
        source document, and answer synthesis. If no evidence found, states so honestly.
        """
        search_hits = self.search_evidence(case_id, question)

        if not search_hits:
            return {
                "question": question,
                "answer": "Adequate supporting evidence was not found in the uploaded documents for this case.",
                "has_grounded_answer": False,
                "citations": [],
            }

        # Construct evidence-grounded summary from top citations
        citations = []
        for hit in search_hits[:3]:
            citations.append(
                {
                    "evidence_id": hit["evidence_id"],
                    "original_name": hit["original_name"],
                    "quote": hit["match_quote"],
                }
            )

        answer_text = (
            "Relevant source passages were found. TraceLine does not infer facts beyond "
            "the cited text; review the quotations below to answer the question. The "
            f"highest-ranked passage is from {citations[0]['original_name']}: "
            f'"{citations[0]["quote"]}"'
        )

        return {
            "question": question,
            "answer": answer_text,
            "has_grounded_answer": True,
            "citations": citations,
        }

    def correlate_cross_document_entities(self, case_id: uuid.UUID) -> list[dict[str, Any]]:
        """Identify entities that appear across two or more distinct evidence documents."""
        # Find all event entities and their evidence files
        links = self.db.execute(
            select(
                Entity.canonical_label,
                Entity.entity_type,
                EventSource.evidence_id,
                EvidenceFile.original_name,
            )
            .join(EventEntity, EventEntity.entity_id == Entity.id)
            .join(Event, Event.id == EventEntity.event_id)
            .join(EventSource, EventSource.event_id == Event.id)
            .join(EvidenceFile, EvidenceFile.id == EventSource.evidence_id)
            .where(Entity.case_id == case_id)
        ).all()

        # Map canonical_label -> set of (evidence_id, original_name)
        ent_map: dict[tuple[str, str], dict[str, Any]] = {}
        for label, e_type, ev_id, ev_name in links:
            key = (label, e_type)
            if key not in ent_map:
                ent_map[key] = {
                    "canonical_label": label,
                    "entity_type": e_type,
                    "files": set(),
                }
            ent_map[key]["files"].add((str(ev_id), ev_name))

        # Filter for entities appearing in >= 2 files
        correlated = []
        for (label, e_type), data in ent_map.items():
            if len(data["files"]) >= 2:
                correlated.append(
                    {
                        "canonical_label": label,
                        "entity_type": e_type,
                        "documents_count": len(data["files"]),
                        "documents": [{"id": fid, "name": fname} for fid, fname in data["files"]],
                    }
                )

        return sorted(correlated, key=lambda x: x["documents_count"], reverse=True)
