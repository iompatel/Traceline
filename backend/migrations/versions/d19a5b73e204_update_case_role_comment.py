"""update case membership role comment

Revision ID: d19a5b73e204
Revises: c42f81a09d7e
Create Date: 2026-11-01 20:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d19a5b73e204"
down_revision: Union[str, Sequence[str], None] = "c42f81a09d7e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "case_memberships",
        "membership_role",
        existing_type=sa.String(length=50),
        existing_nullable=False,
        comment=(
            "Role within this case (lead_investigator, investigator, reviewer, "
            "approver, viewer)"
        ),
        existing_comment="Role within this specific case (investigator, reviewer, viewer)",
    )


def downgrade() -> None:
    op.alter_column(
        "case_memberships",
        "membership_role",
        existing_type=sa.String(length=50),
        existing_nullable=False,
        comment="Role within this specific case (investigator, reviewer, viewer)",
        existing_comment=(
            "Role within this case (lead_investigator, investigator, reviewer, "
            "approver, viewer)"
        ),
    )
