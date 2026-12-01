"""add nlp intelligence metadata and final approval workflow

Revision ID: c42f81a09d7e
Revises: a81d4e6c2f10
Create Date: 2026-11-01 20:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c42f81a09d7e"
down_revision: Union[str, Sequence[str], None] = "a81d4e6c2f10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    approval_status = postgresql.ENUM(
        "not_ready",
        "pending",
        "approved",
        "rejected",
        "changes_requested",
        name="approval_status",
    )
    approval_status.create(bind, checkfirst=True)

    op.add_column("evidence_extractions", sa.Column("nlp_metadata", postgresql.JSONB(), nullable=True))
    op.add_column(
        "events", sa.Column("confidence", sa.Float(), server_default="0.5", nullable=False)
    )
    op.add_column(
        "events", sa.Column("is_inferred", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.add_column(
        "events",
        sa.Column(
            "approval_status",
            approval_status,
            server_default="not_ready",
            nullable=False,
        ),
    )
    op.add_column("events", sa.Column("reviewed_by", sa.UUID(), nullable=True))
    op.add_column("events", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("events", sa.Column("review_comment", sa.Text(), nullable=True))
    op.add_column("events", sa.Column("approved_by", sa.UUID(), nullable=True))
    op.add_column("events", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("events", sa.Column("approval_comment", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_events_reviewed_by_users",
        "events",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_events_approved_by_users",
        "events",
        "users",
        ["approved_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_events_approval_status", "events", ["approval_status"], unique=False)

    # Existing reviewed events now wait for an explicit supervisor decision.
    op.execute(
        """
        UPDATE events
        SET approval_status = CASE
            WHEN review_status = 'pending' THEN 'not_ready'::approval_status
            ELSE 'pending'::approval_status
        END
        """
    )
    # Case creators become the lead investigator; other investigators retain
    # their normal case role.
    op.execute(
        """
        UPDATE case_memberships AS membership
        SET membership_role = 'lead_investigator'
        FROM cases
        WHERE membership.case_id = cases.id
          AND membership.user_id = cases.created_by
        """
    )
    op.execute(
        """
        INSERT INTO roles (name, description)
        VALUES ('approver', 'Case supervisor — gives final approval or requests changes')
        ON CONFLICT (name) DO NOTHING
        """
    )

    op.alter_column("events", "confidence", server_default=None)
    op.alter_column("events", "is_inferred", server_default=None)
    op.alter_column("events", "approval_status", server_default=None)


def downgrade() -> None:
    op.execute("UPDATE case_memberships SET membership_role = 'investigator' WHERE membership_role = 'lead_investigator'")
    op.execute(
        "DELETE FROM user_roles WHERE role_id IN (SELECT id FROM roles WHERE name = 'approver')"
    )
    op.execute("DELETE FROM roles WHERE name = 'approver'")
    op.drop_index("ix_events_approval_status", table_name="events")
    op.drop_constraint("fk_events_approved_by_users", "events", type_="foreignkey")
    op.drop_constraint("fk_events_reviewed_by_users", "events", type_="foreignkey")
    op.drop_column("events", "approval_comment")
    op.drop_column("events", "approved_at")
    op.drop_column("events", "approved_by")
    op.drop_column("events", "review_comment")
    op.drop_column("events", "reviewed_at")
    op.drop_column("events", "reviewed_by")
    op.drop_column("events", "approval_status")
    op.drop_column("events", "is_inferred")
    op.drop_column("events", "confidence")
    op.drop_column("evidence_extractions", "nlp_metadata")
    postgresql.ENUM(name="approval_status").drop(op.get_bind(), checkfirst=True)
