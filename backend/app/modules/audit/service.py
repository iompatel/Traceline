"""
Audit service — records actions to the audit_logs table.

All significant user actions (create, update, delete, review, export)
are logged here. The audit log is append-only at the application level.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


class AuditService:
    """Records audit events for accountability and traceability."""

    def __init__(self, db: Session):
        self.db = db

    def log(
        self,
        actor_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: uuid.UUID | None = None,
        case_id: uuid.UUID | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """
        Create an audit log entry.

        Args:
            actor_id: UUID of the user performing the action.
            action: Description of the action (e.g., "create_case", "accept_event").
            resource_type: Type of resource affected (e.g., "case", "event", "evidence").
            resource_id: UUID of the affected resource.
            case_id: UUID of the related case, if applicable.
            before: JSON-serializable dict of the state before the action.
            after: JSON-serializable dict of the state after the action.
            ip_address: Client IP address.
        """
        entry = AuditLog(
            actor_id=actor_id,
            case_id=case_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            before_json=before,
            after_json=after,
            ip_address=ip_address,
        )
        self.db.add(entry)
        # Don't commit here — let the caller's transaction handle it
        return entry
