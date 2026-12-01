"""
Report Export and Audit Log API Routes.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.db.models import AuditLog, ReportExport, User
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import require_case_access, require_role
from app.modules.reports.service import ReportService
from app.schemas.reports import (
    AuditLogListResponse,
    AuditLogResponse,
    ReportExportResponse,
    ReportGenerateRequest,
    ReportListResponse,
)

router = APIRouter(tags=["Reports & Audit"])


@router.post(
    "/cases/{case_id}/exports",
    response_model=ReportExportResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_case_report(
    case_id: uuid.UUID,
    body: ReportGenerateRequest,
    current_user: User = Depends(require_role("admin", "investigator", "approver")),
    db: Session = Depends(get_db),
):
    """
    Generate an authorized investigative report in PDF, CSV, or JSON format.
    Computes a SHA-256 digest of the generated file and logs an audit entry.
    """
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator", "approver"),
    )
    service = ReportService(db)
    export_record = service.generate_report(case_id, current_user, body)

    return ReportExportResponse(
        id=export_record.id,
        case_id=export_record.case_id,
        format=export_record.format,
        report_hash=export_record.report_hash,
        generated_at=export_record.generated_at,
    )


@router.get("/cases/{case_id}/exports", response_model=ReportListResponse)
def list_case_reports(
    case_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator", "approver")),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    """List historical report exports generated for a case."""
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator", "approver"),
    )

    total = (
        db.execute(
            select(func.count(ReportExport.id)).where(ReportExport.case_id == case_id)
        ).scalar()
        or 0
    )

    exports = (
        db.execute(
            select(ReportExport)
            .where(ReportExport.case_id == case_id)
            .order_by(ReportExport.generated_at.desc())
            .offset(skip)
            .limit(limit)
        )
        .scalars()
        .all()
    )

    return ReportListResponse(
        reports=[
            ReportExportResponse(
                id=e.id,
                case_id=e.case_id,
                format=e.format,
                report_hash=e.report_hash,
                generated_at=e.generated_at,
            )
            for e in exports
        ],
        total=total,
    )


@router.get("/exports/{export_id}/download")
def download_report(
    export_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator", "approver")),
    db: Session = Depends(get_db),
):
    """Download an export file by its ID (admin/investigator only)."""
    report = db.get(ReportExport, export_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Report export not found."
        )
    require_case_access(
        report.case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator", "investigator", "approver"),
    )

    if not report.storage_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report file is not available.",
        )
    file_path = settings.exports_storage_path / report.storage_key
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Report file not found on disk."
        )

    media_map = {
        "pdf": "application/pdf",
        "csv": "text/csv",
        "json": "application/json",
    }
    media_type = media_map.get(report.format, "application/octet-stream")

    AuditService(db).log(
        actor_id=current_user.id,
        action="download_report",
        resource_type="report_export",
        resource_id=report.id,
        case_id=report.case_id,
        after={"format": report.format, "report_hash": report.report_hash},
    )
    db.commit()

    return FileResponse(
        path=str(file_path),
        filename=report.storage_key,
        media_type=media_type,
    )


@router.get("/cases/{case_id}/audit", response_model=AuditLogListResponse)
def get_case_audit_logs(
    case_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "reviewer", "investigator", "approver")),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    """
    Retrieve append-only audit trail logs for a case.
    Shows who modified what, when, before-and-after values.
    """
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=(
            "lead_investigator",
            "investigator",
            "reviewer",
            "approver",
        ),
    )

    total = (
        db.execute(select(func.count(AuditLog.id)).where(AuditLog.case_id == case_id)).scalar() or 0
    )

    logs = (
        db.execute(
            select(AuditLog)
            .where(AuditLog.case_id == case_id)
            .order_by(AuditLog.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    actor_ids = {log.actor_id for log in logs if log.actor_id}
    actor_names = {}
    if actor_ids:
        actor_names = dict(
            db.execute(select(User.id, User.full_name).where(User.id.in_(actor_ids))).all()
        )

    return AuditLogListResponse(
        logs=[
            AuditLogResponse(
                id=log.id,
                actor_id=log.actor_id,
                actor_name=actor_names.get(log.actor_id) if log.actor_id else None,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=log.resource_id,
                before_json=log.before_json,
                after_json=log.after_json,
                ip_address=log.ip_address,
                created_at=log.created_at,
            )
            for log in logs
        ],
        total=total,
    )
