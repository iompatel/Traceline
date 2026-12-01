"""add durable processing job leases

Revision ID: a81d4e6c2f10
Revises: 7f4c2a91d6b3
Create Date: 2026-10-31 18:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a81d4e6c2f10"
down_revision: Union[str, Sequence[str], None] = "7f4c2a91d6b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("processing_jobs", sa.Column("requested_by", sa.UUID(), nullable=True))
    op.add_column(
        "processing_jobs",
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("processing_jobs", sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("processing_jobs", sa.Column("worker_id", sa.String(length=100), nullable=True))
    op.create_foreign_key(
        "fk_processing_jobs_requested_by_users",
        "processing_jobs",
        "users",
        ["requested_by"],
        ["id"],
        ondelete="SET NULL",
    )

    # Retain the newest active row if an older development database contains
    # duplicate queued/running jobs, and close the rest before adding the guard.
    op.execute(
        """
        WITH ranked AS (
            SELECT id, row_number() OVER (
                PARTITION BY evidence_id ORDER BY created_at DESC
            ) AS rn
            FROM processing_jobs
            WHERE status IN ('queued', 'running')
        )
        UPDATE processing_jobs
        SET status = 'failed',
            error_message = 'Superseded during durable-queue migration',
            completed_at = now()
        WHERE id IN (SELECT id FROM ranked WHERE rn > 1)
        """
    )
    op.create_index(
        "uq_processing_jobs_active_evidence",
        "processing_jobs",
        ["evidence_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )
    op.alter_column("processing_jobs", "attempts", server_default=None)


def downgrade() -> None:
    op.drop_index("uq_processing_jobs_active_evidence", table_name="processing_jobs")
    op.drop_constraint(
        "fk_processing_jobs_requested_by_users", "processing_jobs", type_="foreignkey"
    )
    op.drop_column("processing_jobs", "worker_id")
    op.drop_column("processing_jobs", "locked_at")
    op.drop_column("processing_jobs", "attempts")
    op.drop_column("processing_jobs", "requested_by")
