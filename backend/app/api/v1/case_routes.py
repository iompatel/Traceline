"""
Case management API routes.

Handles creation, listing, updating, and member management for cases.
All operations enforce role and case-membership authorization.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.models import Case, CaseMembership, CaseStatus, User
from app.modules.auth.dependencies import CurrentUser, require_role
from app.schemas.cases import (
    CaseCreateRequest,
    CaseListResponse,
    CaseMemberAddRequest,
    CaseMemberResponse,
    CaseResponse,
    CaseUpdateRequest,
)

router = APIRouter(prefix="/cases", tags=["Cases"])


def _case_to_response(case: Case, member_count: int | None = None) -> CaseResponse:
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
    )


def _verify_case_access(
    case_id: uuid.UUID, user: User, db: Session
) -> Case:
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
    The creator is automatically added as a member with investigator role.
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

    # Auto-add creator as investigator member
    membership = CaseMembership(
        case_id=case.id,
        user_id=current_user.id,
        membership_role="investigator",
        granted_by=current_user.id,
    )
    db.add(membership)
    db.commit()
    db.refresh(case)

    return _case_to_response(case, member_count=1)


@router.get("", response_model=CaseListResponse)
def list_cases(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
    status_filter: str | None = None,
):
    """
    List cases accessible to the current user.
    Admins see all cases; others see only their assigned cases.
    """
    if current_user.has_role("admin"):
        query = select(Case)
    else:
        query = (
            select(Case)
            .join(CaseMembership, CaseMembership.case_id == Case.id)
            .where(CaseMembership.user_id == current_user.id)
        )

    if status_filter:
        query = query.where(Case.status == status_filter)

    total = db.execute(
        select(func.count()).select_from(query.subquery())
    ).scalar() or 0

    cases = db.execute(
        query.order_by(Case.created_at.desc()).offset(skip).limit(limit)
    ).scalars().all()

    result = []
    for case in cases:
        mc = db.execute(
            select(func.count(CaseMembership.id)).where(CaseMembership.case_id == case.id)
        ).scalar() or 0
        result.append(_case_to_response(case, member_count=mc))

    return CaseListResponse(cases=result, total=total)


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """Get details of a specific case. Requires case access."""
    case = _verify_case_access(case_id, current_user, db)
    mc = db.execute(
        select(func.count(CaseMembership.id)).where(CaseMembership.case_id == case.id)
    ).scalar() or 0
    return _case_to_response(case, member_count=mc)


@router.patch("/{case_id}", response_model=CaseResponse)
def update_case(
    case_id: uuid.UUID,
    body: CaseUpdateRequest,
    current_user: User = Depends(require_role("admin", "investigator")),
    db: Session = Depends(get_db),
):
    """Update case metadata. Requires admin or investigator role with case access."""
    case = _verify_case_access(case_id, current_user, db)

    if body.title is not None:
        case.title = body.title.strip()
    if body.description is not None:
        case.description = body.description
    if body.status is not None:
        case.status = CaseStatus(body.status)

    db.commit()
    db.refresh(case)
    return _case_to_response(case)


@router.post("/{case_id}/members", response_model=CaseMemberResponse, status_code=status.HTTP_201_CREATED)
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
    user = db.get(User, body.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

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


@router.get("/{case_id}/members", response_model=list[CaseMemberResponse])
def list_case_members(
    case_id: uuid.UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    """List members of a case. Requires case access."""
    _verify_case_access(case_id, current_user, db)

    memberships = db.execute(
        select(CaseMembership).where(CaseMembership.case_id == case_id)
    ).scalars().all()

    result = []
    for m in memberships:
        user = db.get(User, m.user_id)
        result.append(CaseMemberResponse(
            id=m.id,
            user_id=m.user_id,
            user_name=user.full_name if user else "Unknown",
            user_email=user.email if user else "",
            membership_role=m.membership_role,
            created_at=m.created_at,
        ))
    return result
