"""
Notification API routes — the per-user notification panel backend.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import CaseMembership, User
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.notifications.service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationItem(BaseModel):
    id: uuid.UUID
    title: str
    message: str
    type: str
    case_id: uuid.UUID | None
    is_read: bool
    created_at: str


@router.get("")
def list_notifications(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    unread_only: bool = False,
    limit: int = Query(30, ge=1, le=100),
    case_id: uuid.UUID | None = None,
):
    """List the current user's notifications with the unread badge count."""
    service = NotificationService(db)
    items = service.list_for_user(
        current_user.id,
        unread_only=unread_only,
        limit=limit,
        case_id=case_id,
    )
    return {
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "type": n.type,
                "case_id": n.case_id,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in items
        ],
        "unread_count": service.unread_count(current_user.id, case_id=case_id),
    }


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Mark a single notification as read (owner only)."""
    if not NotificationService(db).mark_read(notification_id, current_user.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    db.commit()


@router.post("/read-all", status_code=status.HTTP_200_OK)
def mark_all_notifications_read(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    case_id: uuid.UUID | None = None,
):
    """Mark every unread notification of the current user as read."""
    count = NotificationService(db).mark_all_read(current_user.id, case_id=case_id)
    db.commit()
    return {"marked_read": count}


class BroadcastRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    type: str = Field(default="info", pattern="^(info|success|warning|error)$")
    # all platform users, or just the members of one case
    case_id: uuid.UUID | None = None


@router.post("/send", status_code=status.HTTP_201_CREATED)
def send_notification(
    body: BroadcastRequest,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Admin broadcast: send an in-app notification to every user, or scope it
    to the members of one case. The admin's own bell is excluded.
    """
    service = NotificationService(db)

    if body.case_id:
        member_ids = (
            db.execute(select(CaseMembership.user_id).where(CaseMembership.case_id == body.case_id))
            .scalars()
            .all()
        )
        recipients = [u for u in member_ids if u != admin.id]
    else:
        recipients = list(db.execute(select(User.id)).scalars().all())
        recipients = [u for u in recipients if u != admin.id]

    for uid in recipients:
        service.create(uid, body.title, body.message, type=body.type, case_id=body.case_id)
    AuditService(db).log(
        actor_id=admin.id,
        action="send_notification",
        resource_type="notification_broadcast",
        case_id=body.case_id,
        after={
            "title": body.title,
            "type": body.type,
            "recipient_count": len(recipients),
        },
    )
    db.commit()
    return {"sent": len(recipients)}
