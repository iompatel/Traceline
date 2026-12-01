"""
Admin analytics API — aggregate platform statistics for the dashboard.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import (
    ApprovalStatus,
    AuditLog,
    Case,
    CaseStatus,
    Entity,
    Event,
    EvidenceFile,
    IngestionStatus,
    ReportExport,
    ReviewStatus,
    Role,
    User,
    UserRole,
)
from app.modules.auth.dependencies import require_role

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/stats")
def admin_stats(_admin=Depends(require_role("admin")), db: Session = Depends(get_db)):
    """Aggregated counts across the whole platform for the admin dashboard."""

    def count(model, *filters):
        q = select(func.count(model.id))
        if filters:
            q = q.where(*filters)
        return db.execute(q).scalar() or 0

    users_total = count(User)
    users_active = count(User, User.is_active.is_(True))

    role_rows = db.execute(
        select(Role.name, func.count(UserRole.user_id))
        .join(UserRole, UserRole.role_id == Role.id)
        .group_by(Role.name)
    ).all()

    evidence_total = count(EvidenceFile)
    evidence_bytes = (
        db.execute(select(func.coalesce(func.sum(EvidenceFile.size_bytes), 0))).scalar() or 0
    )

    event_rows = db.execute(
        select(Event.review_status, func.count(Event.id)).group_by(Event.review_status)
    ).all()
    review_counts = {status.value: 0 for status in ReviewStatus}
    for status_value, n in event_rows:
        review_counts[status_value.value if hasattr(status_value, "value") else status_value] = n
    approval_rows = db.execute(
        select(Event.approval_status, func.count(Event.id)).group_by(Event.approval_status)
    ).all()
    approval_counts = {status.value: 0 for status in ApprovalStatus}
    for approval_value, count_value in approval_rows:
        approval_counts[
            approval_value.value if hasattr(approval_value, "value") else approval_value
        ] = count_value

    report_rows = db.execute(
        select(ReportExport.format, func.count(ReportExport.id)).group_by(ReportExport.format)
    ).all()

    recent = (
        db.execute(
            select(AuditLog)
            .where(AuditLog.action != "queue_process_evidence")
            .order_by(AuditLog.created_at.desc())
            .limit(12)
        )
        .scalars()
        .all()
    )
    actor_ids = {r.actor_id for r in recent if r.actor_id}
    actors = {}
    if actor_ids:
        rows = db.execute(select(User.id, User.full_name).where(User.id.in_(actor_ids))).all()
        actors = {str(row[0]): row[1] for row in rows}

    return {
        "generated_at": datetime.now(UTC),
        "users": {
            "total": users_total,
            "active": users_active,
            "by_role": {name: n for name, n in role_rows},
        },
        "cases": {
            "total": count(Case),
            "open": count(Case, Case.status == CaseStatus.open),
            "closed": count(Case, Case.status == CaseStatus.closed),
            "archived": count(Case, Case.status == CaseStatus.archived),
        },
        "evidence": {
            "total": evidence_total,
            "pending": count(
                EvidenceFile, EvidenceFile.ingestion_status == IngestionStatus.pending
            ),
            "processing": count(
                EvidenceFile, EvidenceFile.ingestion_status == IngestionStatus.processing
            ),
            "completed": count(
                EvidenceFile, EvidenceFile.ingestion_status == IngestionStatus.completed
            ),
            "failed": count(EvidenceFile, EvidenceFile.ingestion_status == IngestionStatus.failed),
            "storage_mb": round(evidence_bytes / (1024 * 1024), 2),
        },
        "events": {
            "total": count(Event),
            **review_counts,
            "approval": approval_counts,
        },
        "entities": count(Entity),
        "reports": {
            "total": count(ReportExport),
            "by_format": {fmt: n for fmt, n in report_rows},
        },
        "recent_activity": [
            {
                "action": r.action,
                "actor": actors.get(str(r.actor_id), "System"),
                "resource_type": r.resource_type,
                "created_at": r.created_at,
            }
            for r in recent
        ],
    }
