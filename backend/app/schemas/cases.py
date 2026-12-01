"""
Pydantic schemas for case management.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CaseCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    # Letters, digits, dash, underscore only — no path tricks or whitespace
    case_number: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9][A-Za-z0-9\-_]*$")
    description: str | None = Field(None, max_length=5000)


class CaseUpdateRequest(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    description: str | None = Field(None, max_length=5000)
    status: str | None = Field(None, pattern="^(open|closed|archived)$")


class CaseMemberAddRequest(BaseModel):
    user_id: uuid.UUID
    membership_role: str = Field(
        default="viewer",
        pattern="^(lead_investigator|investigator|reviewer|approver|viewer)$",
    )


class CaseMemberUpdateRequest(BaseModel):
    membership_role: str = Field(
        pattern="^(lead_investigator|investigator|reviewer|approver|viewer)$",
    )


class CaseMemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    user_email: str
    membership_role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CaseResponse(BaseModel):
    id: uuid.UUID
    title: str
    case_number: str
    description: str | None
    status: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    member_count: int | None = None
    current_membership_role: str | None = None

    model_config = {"from_attributes": True}


class CaseListResponse(BaseModel):
    cases: list[CaseResponse]
    total: int
