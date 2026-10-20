"""
TraceLine — NLP Interactive Pipeline & Demo API Routes.

Provides endpoints for:
1. Live testing and visual breakdown of arbitrary evidence text through
   the 6-stage NLP extraction pipeline (sentences, entities, temporal, events).
2. Seed / reset demonstration case 'Operation Aegis'.
"""

import time
from typing import Any
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.modules.nlp.preprocessing import TextPreprocessor
from app.modules.nlp.entities import NamedEntityRecognizer
from app.modules.nlp.temporal import TemporalExtractor
from app.modules.nlp.events import EventExtractor
from app.db.seed_demo_case import seed_demo_case

router = APIRouter(prefix="/nlp", tags=["nlp-pipeline"])
demo_case_router = APIRouter(prefix="/cases", tags=["cases"])


class NLPAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=10000, description="Raw evidence text to analyze")


class ExtractedEntityItem(BaseModel):
    label: str
    text: str
    start_offset: int
    end_offset: int
    confidence: float
    source: str


class TemporalExpressionItem(BaseModel):
    text: str
    normalized_start: str | None
    normalized_end: str | None
    precision: str
    status: str


class CandidateEventItem(BaseModel):
    event_type: str
    description: str
    action_phrase: str
    supporting_quote: str
    start_offset: int
    end_offset: int
    precision: str
    normalized_start: str | None
    confidence: float
    entities: list[str]


class SentenceItem(BaseModel):
    text: str
    start_offset: int
    end_offset: int


class NLPAnalyzeResponse(BaseModel):
    original_text: str
    execution_time_ms: float
    sentences: list[SentenceItem]
    entities: list[ExtractedEntityItem]
    temporal_expressions: list[TemporalExpressionItem]
    candidate_events: list[CandidateEventItem]


@router.post("/analyze", response_model=NLPAnalyzeResponse)
def analyze_text(payload: NLPAnalyzeRequest):
    """
    Live NLP Pipeline Analyzer for examiners and demonstrators.
    Processes arbitrary text snippet through all stages:
    1. Sentence boundary segmentation with zero offset drift.
    2. Named Entity Recognition (spaCy linguistic models + forensic identifier regexes).
    3. Rule-based Temporal Normalization into UTC with zero year hallucination.
    4. Grounded Candidate Event Synthesis with action trigger phrases.
    """
    start_time = time.perf_counter()
    raw_text = payload.text

    # Stage 1: Sentence segmentation
    preprocessor = TextPreprocessor()
    sentences = preprocessor.segment_sentences(raw_text)

    # Stage 2: Entity recognition
    ner = NamedEntityRecognizer()
    entities = ner.extract_entities(raw_text)

    # Stage 3: Temporal extraction
    temporal = TemporalExtractor()
    time_expressions = temporal.extract_temporal_expressions(raw_text)

    # Stage 4: Event extraction
    event_extractor = EventExtractor()
    candidate_events = event_extractor.extract_events(raw_text)

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return NLPAnalyzeResponse(
        original_text=raw_text,
        execution_time_ms=elapsed_ms,
        sentences=[
            SentenceItem(text=s.text, start_offset=s.start_offset, end_offset=s.end_offset)
            for s in sentences
        ],
        entities=[
            ExtractedEntityItem(
                label=e.label,
                text=e.text,
                start_offset=e.start_offset,
                end_offset=e.end_offset,
                confidence=round(e.confidence, 2),
                source=e.source,
            )
            for e in entities
        ],
        temporal_expressions=[
            TemporalExpressionItem(
                text=t.raw_expression,
                normalized_start=t.normalized_start.isoformat() if t.normalized_start else None,
                normalized_end=t.normalized_end.isoformat() if t.normalized_end else None,
                precision=t.precision,
                status=t.normalization_status,
            )
            for t in time_expressions
        ],
        candidate_events=[
            CandidateEventItem(
                event_type=ev.event_type,
                description=ev.description,
                action_phrase=ev.action_phrase,
                supporting_quote=ev.supporting_quote,
                start_offset=ev.start_offset,
                end_offset=ev.end_offset,
                precision=ev.temporal_info.precision,
                normalized_start=(
                    ev.temporal_info.normalized_start.isoformat()
                    if ev.temporal_info.normalized_start
                    else None
                ),
                confidence=round(ev.confidence, 2),
                entities=[ent.text for ent in ev.entities],
            )
            for ev in candidate_events
        ],
    )


@demo_case_router.post("/seed-demo")
def seed_demo_endpoint():
    """Seed or verify preloaded demonstration case 'Operation Aegis'."""
    try:
        seed_demo_case()
        return {"status": "ok", "message": "Demonstration case 'Operation Aegis' ready."}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to seed demo case: {str(e)}",
        )
