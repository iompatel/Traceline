"""
Notification service — creates and manages in-app notifications.

Notifications are fanned out to every member of the affected case
(excluding the acting user) so investigators, reviewers and viewers all
see relevant activity in their notification panel.
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import CaseMembership, Notification


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        user_id: uuid.UUID,
        title: str,
        message: str,
        type: str = "info",
        case_id: uuid.UUID | None = None,
    ) -> Notification:
        entry = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type,
            case_id=case_id,
        )
        self.db.add(entry)
        return entry

    def notify_case_members(
        self,
        case_id: uuid.UUID,
        actor_id: uuid.UUID,
        title: str,
        message: str,
        type: str = "info",
    ) -> int:
        """Create one notification per case member except the acting user."""
        member_ids = (
            self.db.execute(select(CaseMembership.user_id).where(CaseMembership.case_id == case_id))
            .scalars()
            .all()
        )
        count = 0
        for uid in member_ids:
            if uid == actor_id:
                continue
            self.create(uid, title, message, type=type, case_id=case_id)
            count += 1
        return count

    def list_for_user(
        self,
        user_id: uuid.UUID,
        unread_only: bool = False,
        limit: int = 30,
        case_id: uuid.UUID | None = None,
    ) -> list[Notification]:
        query = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            query = query.where(Notification.is_read.is_(False))
        if case_id:
            query = query.where(Notification.case_id == case_id)
        return list(
            self.db.execute(query.order_by(Notification.created_at.desc()).limit(limit))
            .scalars()
            .all()
        )

    def unread_count(self, user_id: uuid.UUID, case_id: uuid.UUID | None = None) -> int:
        query = select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        if case_id:
            query = query.where(Notification.case_id == case_id)
        return int(self.db.execute(query).scalar_one())

    def mark_read(self, notification_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        entry = self.db.get(Notification, notification_id)
        if not entry or entry.user_id != user_id:
            return False
        entry.is_read = True
        return True

    def mark_all_read(self, user_id: uuid.UUID, case_id: uuid.UUID | None = None) -> int:
        query = update(Notification).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        if case_id:
            query = query.where(Notification.case_id == case_id)
        result = self.db.execute(query.values(is_read=True))
        return int(getattr(result, "rowcount", 0) or 0)
