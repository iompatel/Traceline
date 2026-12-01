"""Grounded NLP intelligence endpoints for cases and evidence."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import EvidenceFile
from app.modules.analysis.service import CaseInsightService
from app.modules.auth.dependencies import CurrentUser, require_case_access

router = APIRouter(tags=["NLP Intelligence"])


@router.get("/cases/{case_id}/insights")
def get_case_insights(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    """Return an extractive, source-grounded case intelligence briefing."""
    require_case_access(case_id, current_user, db)
    return CaseInsightService(db).get_case_insights(case_id)


@router.get("/evidence/{evidence_id}/insights")
def get_evidence_insights(
    evidence_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    """Return document-level language, topics, summary, signals, and quality metadata."""
    evidence = db.get(EvidenceFile, evidence_id)
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    require_case_access(evidence.case_id, current_user, db)
    return CaseInsightService(db).get_evidence_insights(evidence_id)
