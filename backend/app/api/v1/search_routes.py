"""
Advanced Search, Grounded Q&A, and Cross-Document Correlation API Routes.
"""

from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import CurrentUser, require_case_access
from app.modules.search.service import EvidenceSearchService

router = APIRouter(tags=["Search & Analysis"])


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.get("/cases/{case_id}/search")
def search_case_evidence(
    case_id: uuid.UUID,
    q: str = Query(..., min_length=2),
    current_user: CurrentUser = None,
    db: Session = Depends(get_db),
):
    """Search extracted text across all case evidence with matched character offsets."""
    require_case_access(case_id, current_user, db)
    service = EvidenceSearchService(db)
    results = service.search_evidence(case_id, q)
    return {"query": q, "results": results, "total": len(results)}


@router.post("/cases/{case_id}/qa")
def question_answering(
    case_id: uuid.UUID,
    body: QuestionRequest,
    current_user: CurrentUser = None,
    db: Session = Depends(get_db),
):
    """
    Evidence-grounded Question Answering.
    Synthesizes answers accompanied by exact source document citations and quotes.
    """
    require_case_access(case_id, current_user, db)
    service = EvidenceSearchService(db)
    return service.answer_question(case_id, body.question)


@router.get("/cases/{case_id}/correlations")
def get_cross_document_correlations(
    case_id: uuid.UUID,
    current_user: CurrentUser = None,
    db: Session = Depends(get_db),
):
    """Discover entities that connect multiple separate evidence files in the case."""
    require_case_access(case_id, current_user, db)
    service = EvidenceSearchService(db)
    correlations = service.correlate_cross_document_entities(case_id)
    return {"correlations": correlations, "total": len(correlations)}
