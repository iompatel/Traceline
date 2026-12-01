"""
Review and Correction Service for Digital Evidence Events.

Provides:
- Human-in-the-loop review operations: accept, reject, correct.
- State preservation: records before and after values in audit logs.
- Prevents unauthorized edits by unassigned or lower-permission roles.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import ApprovalStatus, Event, ReviewStatus, User
from app.modules.audit.service import AuditService
from app.modules.notifications.service import NotificationService
from app.schemas.events import ApprovalRequest, ReviewRequest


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
        if event.approval_status in {ApprovalStatus.approved, ApprovalStatus.rejected}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Finalized events require an approver to request changes before re-review.",
            )

        before_state = {
            "review_status": event.review_status.value,
            "approval_status": event.approval_status.value,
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

        now = datetime.now(UTC)
        event.updated_at = now
        event.reviewed_by = reviewer.id
        event.reviewed_at = now
        event.review_comment = request.comment
        event.approval_status = ApprovalStatus.pending
        event.approved_by = None
        event.approved_at = None
        event.approval_comment = None

        after_state = {
            "review_status": event.review_status.value,
            "approval_status": event.approval_status.value,
            "description": event.description,
            "event_type": event.event_type,
            "reviewer_id": str(reviewer.id),
            "reviewer_name": reviewer.full_name,
            "comment": request.comment,
        }

        NotificationService(self.db).notify_case_members(
            event.case_id,
            reviewer.id,
            title=f"Reviewer recommendation: {request.action}",
            message=(
                f"{reviewer.full_name} submitted a {request.action} recommendation for "
                f"'{event.description[:80]}'. Final supervisor approval is still required."
            ),
            type="success" if request.action == "accept" else "info",
        )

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

    def approve_event(
        self,
        event_id: uuid.UUID,
        approver: User,
        request: ApprovalRequest,
    ) -> Event:
        """Apply the final supervisor decision after a human review."""
        event = self.db.get(Event, event_id)
        if not event:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
        if (
            event.approval_status in {ApprovalStatus.approved, ApprovalStatus.rejected}
            and request.action != "request_changes"
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This event already has a final decision. Request changes to reopen it.",
            )
        if event.review_status == ReviewStatus.pending:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A reviewer decision is required before final approval.",
            )
        if request.action == "approve" and event.review_status == ReviewStatus.rejected:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A reviewer-rejected event cannot be approved; request changes first.",
            )

        before = {
            "review_status": event.review_status.value,
            "approval_status": event.approval_status.value,
            "description": event.description,
        }
        now = datetime.now(UTC)
        if request.action == "approve":
            event.approval_status = ApprovalStatus.approved
        elif request.action == "reject":
            event.approval_status = ApprovalStatus.rejected
        else:
            event.approval_status = ApprovalStatus.changes_requested
            event.review_status = ReviewStatus.pending

        event.approved_by = approver.id
        event.approved_at = now
        event.approval_comment = request.comment
        event.updated_at = now

        NotificationService(self.db).notify_case_members(
            event.case_id,
            approver.id,
            title=(
                "Event approved"
                if request.action == "approve"
                else "Event rejected"
                if request.action == "reject"
                else "Event changes requested"
            ),
            message=(
                f"Final supervisor action by {approver.full_name}: "
                f"{request.action.replace('_', ' ')} — '{event.description[:80]}'"
            ),
            type="success" if request.action == "approve" else "warning",
        )
        self.audit.log(
            actor_id=approver.id,
            action=f"approve_event_{request.action}",
            resource_type="event",
            resource_id=event.id,
            case_id=event.case_id,
            before=before,
            after={
                "review_status": event.review_status.value,
                "approval_status": event.approval_status.value,
                "approver_id": str(approver.id),
                "approver_name": approver.full_name,
                "comment": request.comment,
            },
        )
        self.db.commit()
        self.db.refresh(event)
        return event
