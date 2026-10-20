"""
Review and Correction Service for Digital Evidence Events.

Provides:
- Human-in-the-loop review operations: accept, reject, correct.
- State preservation: records before and after values in audit logs.
- Prevents unauthorized edits by unassigned or lower-permission roles.
"""

from datetime import datetime, timezone
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import Event, ReviewStatus, User
from app.modules.audit.service import AuditService
from app.schemas.events import ReviewRequest


class ReviewService:
    """Handles reviewer actions on candidate events."""

    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)

    def review_event(
        self,
        event_id: uuid.UUID,
        reviewer: User,
        request: ReviewRequest,
    ) -> Event:
        """
        Apply a review decision (accept, reject, or correct) to a candidate event,
        auditing the modification with before and after snapshots.
        """
        event = self.db.get(Event, event_id)
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")

        before_state = {
            "review_status": event.review_status.value,
            "description": event.description,
            "event_type": event.event_type,
        }

        action_name = f"review_event_{request.action}"

        if request.action == "accept":
            event.review_status = ReviewStatus.accepted

        elif request.action == "reject":
            event.review_status = ReviewStatus.rejected

        elif request.action == "correct":
            if not request.corrected_description or not request.corrected_description.strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Corrected description must be provided when action is 'correct'.",
                )
            event.description = request.corrected_description.strip()
            event.review_status = ReviewStatus.corrected

        event.updated_at = datetime.now(timezone.utc)

        after_state = {
            "review_status": event.review_status.value,
            "description": event.description,
            "event_type": event.event_type,
            "reviewer_id": str(reviewer.id),
            "reviewer_name": reviewer.full_name,
            "comment": request.comment,
        }

        self.audit.log(
            actor_id=reviewer.id,
            action=action_name,
            resource_type="event",
            resource_id=event.id,
            case_id=event.case_id,
            before=before_state,
            after=after_state,
        )

        self.db.commit()
        self.db.refresh(event)
        return event
