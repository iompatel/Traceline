"""
Case management API routes.

Handles creation, listing, updating, and member management for cases.
All operations enforce role and case-membership authorization.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import (
    ApprovalStatus,
    Case,
    CaseMembership,
    CaseStatus,
    Event,
    ReviewStatus,
    User,
)
from app.modules.audit.service import AuditService
from app.modules.auth.dependencies import (
    CASE_ROLE_TO_SYSTEM_ROLE,
    CurrentUser,
    require_case_access,
    require_role,
)
from app.modules.notifications.service import NotificationService
from app.schemas.cases import (
    CaseCreateRequest,
    CaseListResponse,
    CaseMemberAddRequest,
    CaseMemberResponse,
    CaseMemberUpdateRequest,
    CaseResponse,
    CaseUpdateRequest,
)

router = APIRouter(prefix="/cases", tags=["Cases"])
logger = logging.getLogger("traceline.cases")


def _case_to_response(
    case: Case,
    member_count: int | None = None,
    current_membership_role: str | None = None,
) -> CaseResponse:
    return CaseResponse(
        id=case.id,
        title=case.title,
        case_number=case.case_number,
        description=case.description,
        status=case.status.value,
        created_by=case.created_by,
        created_at=case.created_at,
        updated_at=case.updated_at,
        member_count=member_count,
        current_membership_role=current_membership_role,
    )


def _verify_case_access(case_id: uuid.UUID, user: User, db: Session) -> Case:
    """
    Verify the user has access to the case. Returns the case object.
    Admins can access any case. Other users must have a membership.
    """
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    if user.has_role("admin"):
        return case

    membership = db.execute(
        select(CaseMembership).where(
            CaseMembership.case_id == case_id,
            CaseMembership.user_id == user.id,
        )
    ).scalar_one_or_none()

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this case.",
        )
    return case


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    body: CaseCreateRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """
    Create a new case. Only admins and investigators can create cases.
    The creator is automatically added as the lead investigator.
    """
    # Check for duplicate case number
    existing = db.execute(
        select(Case).where(Case.case_number == body.case_number)
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A case with this number already exists.",
        )

    case = Case(
        title=body.title.strip(),
        case_number=body.case_number.strip(),
        description=body.description,
        created_by=current_user.id,
    )
    db.add(case)
    db.flush()

    # Auto-add creator as the single lead investigator.
    membership = CaseMembership(
        case_id=case.id,
        user_id=current_user.id,
        membership_role="lead_investigator",
        granted_by=current_user.id,
    )
    db.add(membership)
    AuditService(db).log(
        actor_id=current_user.id,
        action="create_case",
        resource_type="case",
        resource_id=case.id,
        case_id=case.id,
        after={
            "case_number": case.case_number,
            "title": case.title,
            "status": case.status.value,
        },
    )
    db.commit()
    db.refresh(case)

    return _case_to_response(
        case,
        member_count=1,
        current_membership_role=(
            "admin" if current_user.has_role("admin") else "lead_investigator"
        ),
    )


@router.get("", response_model=CaseListResponse)
def list_cases(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: str | None = Query(None, pattern="^(open|closed|archived)$"),
):
    """
    List cases accessible to the current user.
    Admins see all cases; others see only their assigned cases.
    """
    member_counts = (
        select(
            CaseMembership.case_id.label("case_id"),
            func.count(CaseMembership.id).label("member_count"),
        )
        .group_by(CaseMembership.case_id)
        .subquery()
    )
    query = select(
        Case,
        func.coalesce(member_counts.c.member_count, 0),
    ).outerjoin(member_counts, member_counts.c.case_id == Case.id)
    if not current_user.has_role("admin"):
        query = query.join(CaseMembership, CaseMembership.case_id == Case.id).where(
            CaseMembership.user_id == current_user.id
        )

    if status_filter:
        query = query.where(Case.status == status_filter)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar() or 0

    rows = db.execute(query.order_by(Case.created_at.desc()).offset(skip).limit(limit)).all()

    if current_user.has_role("admin"):
        role_by_case = {case.id: "admin" for case, _ in rows}
    else:
        case_ids = [case.id for case, _ in rows]
        memberships = db.execute(
            select(CaseMembership.case_id, CaseMembership.membership_role).where(
                CaseMembership.user_id == current_user.id,
                CaseMembership.case_id.in_(case_ids),
            )
        ).all()
        role_by_case = {case_id: role for case_id, role in memberships}
    result = [
        _case_to_response(
            case,
            member_count=int(member_count),
            current_membership_role=role_by_case.get(case.id),
        )
        for case, member_count in rows
    ]

    return CaseListResponse(cases=result, total=total)


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Get details of a specific case. Requires case access."""
    case = _verify_case_access(case_id, current_user, db)
    mc = (
        db.execute(
            select(func.count(CaseMembership.id)).where(CaseMembership.case_id == case.id)
        ).scalar()
        or 0
    )
    membership_role = "admin"
    if not current_user.has_role("admin"):
        membership_role = db.execute(
            select(CaseMembership.membership_role).where(
                CaseMembership.case_id == case_id,
                CaseMembership.user_id == current_user.id,
            )
        ).scalar_one()
    return _case_to_response(
        case,
        member_count=mc,
        current_membership_role=membership_role,
    )


@router.patch("/{case_id}", response_model=CaseResponse)
def update_case(
    case_id: uuid.UUID,
    body: CaseUpdateRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """Update case metadata. Requires admin or investigator role with case access."""
    case = _verify_case_access(case_id, current_user, db)
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator",),
    )

    before = {
        "title": case.title,
        "description": case.description,
        "status": case.status.value,
    }
    if body.title is not None:
        case.title = body.title.strip()
    if body.description is not None:
        case.description = body.description
    if body.status is not None:
        if body.status == "closed":
            unresolved = db.execute(
                select(func.count(Event.id)).where(
                    Event.case_id == case_id,
                    or_(
                        Event.review_status == ReviewStatus.pending,
                        Event.approval_status.in_(
                            (
                                ApprovalStatus.not_ready,
                                ApprovalStatus.pending,
                                ApprovalStatus.changes_requested,
                            )
                        ),
                    ),
                )
            ).scalar_one()
            if unresolved:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Case cannot be closed: {unresolved} event(s) still require "
                        "review or final approval."
                    ),
                )
        if body.status == "archived" and case.status != CaseStatus.closed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only a closed case can be archived.",
            )
        case.status = CaseStatus(body.status)

    NotificationService(db).notify_case_members(
        case_id,
        current_user.id,
        title="Case updated",
        message=f"Case {case.case_number} was updated by {current_user.full_name}.",
        type="info",
    )
    AuditService(db).log(
        actor_id=current_user.id,
        action="update_case",
        resource_type="case",
        resource_id=case.id,
        case_id=case.id,
        before=before,
        after={
            "title": case.title,
            "description": case.description,
            "status": case.status.value,
        },
    )
    db.commit()
    db.refresh(case)
    return _case_to_response(
        case,
        current_membership_role=(
            "admin" if current_user.has_role("admin") else "lead_investigator"
        ),
    )


@router.post(
    "/{case_id}/members", response_model=CaseMemberResponse, status_code=status.HTTP_201_CREATED
)
def add_case_member(
    case_id: uuid.UUID,
    body: CaseMemberAddRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """
    Add a user to a case. Only admins and investigators (with case access) can add members.
    """
    case = _verify_case_access(case_id, current_user, db)
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator",),
    )
    user = db.get(User, body.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if body.membership_role == "lead_investigator":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case creator is the lead investigator; another lead cannot be assigned.",
        )
    required_role = CASE_ROLE_TO_SYSTEM_ROLE[body.membership_role]
    if body.membership_role != "viewer" and not user.has_role(required_role):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"The target account does not have the global {body.membership_role} role. "
                "Assign that system role first."
            ),
        )

    # Check if already a member
    existing = db.execute(
        select(CaseMembership).where(
            CaseMembership.case_id == case_id,
            CaseMembership.user_id == body.user_id,
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this case.",
        )

    membership = CaseMembership(
        case_id=case.id,
        user_id=body.user_id,
        membership_role=body.membership_role,
        granted_by=current_user.id,
    )
    db.add(membership)
    NotificationService(db).create(
        user_id=body.user_id,
        title="Case access granted",
        message=f"You were added to case {case.case_number} — {case.title} as {body.membership_role}.",
        type="info",
        case_id=case.id,
    )
    AuditService(db).log(
        actor_id=current_user.id,
        action="add_case_member",
        resource_type="case_membership",
        resource_id=membership.id,
        case_id=case.id,
        after={"user_id": str(user.id), "membership_role": membership.membership_role},
    )
    db.commit()
    db.refresh(membership)

    return CaseMemberResponse(
        id=membership.id,
        user_id=membership.user_id,
        user_name=user.full_name,
        user_email=user.email,
        membership_role=membership.membership_role,
        created_at=membership.created_at,
    )


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case_id: uuid.UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    """
    Permanently delete a case and everything attached to it (admin only):
    evidence files + stored disk files, events, entities, reports + files,
    jobs, extractions, memberships. Audit entries are preserved (case_id
    nulled) so the deletion itself remains on the record.
    """
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    from app.core.config import settings as cfg
    from app.db.models import (
        Entity,
        Event,
        EventEntity,
        EventSource,
        EventTime,
        EvidenceExtraction,
        EvidenceFile,
        ProcessingJob,
        ReportExport,
    )

    member_ids = (
        db.execute(select(CaseMembership.user_id).where(CaseMembership.case_id == case_id))
        .scalars()
        .all()
    )
    notification_service = NotificationService(db)
    for member_id in member_ids:
        if member_id != current_user.id:
            # Do not attach the soon-to-be-deleted case FK; the notification
            # must survive to tell members why access disappeared.
            notification_service.create(
                member_id,
                "Case deleted",
                f"Case {case.case_number} — {case.title} was deleted by {current_user.full_name}.",
                type="warning",
            )
    AuditService(db).log(
        actor_id=current_user.id,
        action="delete_case",
        resource_type="case",
        resource_id=case.id,
        before={"case_number": case.case_number, "title": case.title, "status": case.status.value},
    )

    evidence_rows = (
        db.execute(select(EvidenceFile).where(EvidenceFile.case_id == case_id)).scalars().all()
    )
    report_rows = (
        db.execute(select(ReportExport).where(ReportExport.case_id == case_id)).scalars().all()
    )
    evidence_ids = [e.id for e in evidence_rows]
    event_ids = (
        db.execute(select(EventSource.event_id).where(EventSource.evidence_id.in_(evidence_ids)))
        .scalars()
        .all()
        if evidence_ids
        else []
    )
    manual_event_ids = db.execute(select(Event.id).where(Event.case_id == case_id)).scalars().all()
    all_event_ids = list(set(list(event_ids) + list(manual_event_ids)))

    if all_event_ids:
        db.execute(delete(EventEntity).where(EventEntity.event_id.in_(all_event_ids)))
        db.execute(delete(EventTime).where(EventTime.event_id.in_(all_event_ids)))
        db.execute(delete(EventSource).where(EventSource.event_id.in_(all_event_ids)))
        db.execute(delete(Event).where(Event.id.in_(all_event_ids)))
    if evidence_ids:
        db.execute(delete(ProcessingJob).where(ProcessingJob.evidence_id.in_(evidence_ids)))
        db.execute(
            delete(EvidenceExtraction).where(EvidenceExtraction.evidence_id.in_(evidence_ids))
        )
        db.execute(delete(EvidenceFile).where(EvidenceFile.id.in_(evidence_ids)))
    db.execute(delete(Entity).where(Entity.case_id == case_id))
    db.execute(delete(ReportExport).where(ReportExport.case_id == case_id))
    db.execute(delete(CaseMembership).where(CaseMembership.case_id == case_id))
    db.delete(case)
    db.commit()

    # Best-effort disk cleanup after the records are gone
    for e in evidence_rows:
        try:
            f = cfg.evidence_storage_path / e.storage_key
            if f.exists():
                f.unlink()
        except OSError:
            logger.exception("Failed to remove evidence file %s after case deletion", e.storage_key)
    for report in report_rows:
        if not report.storage_key:
            continue
        try:
            report_path = cfg.exports_storage_path / report.storage_key
            report_path.unlink(missing_ok=True)
        except OSError:
            logger.exception(
                "Failed to remove report file %s after case deletion", report.storage_key
            )
    return None


@router.get("/{case_id}/members", response_model=list[CaseMemberResponse])
def list_case_members(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """List members of a case. Requires case access."""
    _verify_case_access(case_id, current_user, db)

    memberships = (
        db.execute(select(CaseMembership).where(CaseMembership.case_id == case_id)).scalars().all()
    )

    result = []
    for m in memberships:
        user = db.get(User, m.user_id)
        result.append(
            CaseMemberResponse(
                id=m.id,
                user_id=m.user_id,
                user_name=user.full_name if user else "Unknown",
                user_email=user.email if user else "",
                membership_role=m.membership_role,
                created_at=m.created_at,
            )
        )
    return result


@router.patch("/{case_id}/members/{user_id}", response_model=CaseMemberResponse)
def update_case_member(
    case_id: uuid.UUID,
    user_id: uuid.UUID,
    body: CaseMemberUpdateRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """Change a member's case-scoped role without changing global privileges."""
    case = _verify_case_access(case_id, current_user, db)
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator",),
    )
    membership = db.execute(
        select(CaseMembership).where(
            CaseMembership.case_id == case_id,
            CaseMembership.user_id == user_id,
        )
    ).scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case member not found.")

    user = db.get(User, user_id)
    if body.membership_role == "lead_investigator" and user_id != case.created_by:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lead investigator ownership cannot be transferred here.",
        )
    required_role = CASE_ROLE_TO_SYSTEM_ROLE[body.membership_role]
    if not user or (body.membership_role != "viewer" and not user.has_role(required_role)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"The account does not have the global {body.membership_role} role.",
        )
    if user_id == case.created_by and body.membership_role != "lead_investigator":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case creator must remain the lead investigator.",
        )

    previous_role = membership.membership_role
    membership.membership_role = body.membership_role
    AuditService(db).log(
        actor_id=current_user.id,
        action="update_case_member",
        resource_type="case_membership",
        resource_id=membership.id,
        case_id=case_id,
        before={"user_id": str(user.id), "membership_role": previous_role},
        after={"user_id": str(user.id), "membership_role": body.membership_role},
    )
    NotificationService(db).create(
        user_id=user.id,
        title="Case role updated",
        message=(
            f"Your role on case {case.case_number} — {case.title} is now "
            f"{body.membership_role.replace('_', ' ')}."
        ),
        type="info",
        case_id=case.id,
    )
    db.commit()
    db.refresh(membership)
    return CaseMemberResponse(
        id=membership.id,
        user_id=user.id,
        user_name=user.full_name,
        user_email=user.email,
        membership_role=membership.membership_role,
        created_at=membership.created_at,
    )


@router.delete("/{case_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_case_member(
    case_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """Revoke a user's access to a case."""
    case = _verify_case_access(case_id, current_user, db)
    require_case_access(
        case_id,
        current_user,
        db,
        allowed_membership_roles=("lead_investigator",),
    )
    if user_id == case.created_by:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The case creator cannot be removed from their case.",
        )
    membership = db.execute(
        select(CaseMembership).where(
            CaseMembership.case_id == case_id,
            CaseMembership.user_id == user_id,
        )
    ).scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case member not found.")
    AuditService(db).log(
        actor_id=current_user.id,
        action="remove_case_member",
        resource_type="case_membership",
        resource_id=membership.id,
        case_id=case_id,
        before={"user_id": str(user_id), "membership_role": membership.membership_role},
    )
    NotificationService(db).create(
        user_id=user_id,
        title="Case access revoked",
        message=f"Your access to case {case.case_number} — {case.title} was removed.",
        type="warning",
    )
    db.delete(membership)
    db.commit()
    return None
