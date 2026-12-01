"""
SQLAlchemy ORM models for TraceLine.

Design decisions:
- UUIDs as primary keys for all domain tables (avoids sequential ID enumeration).
- Integer PK for roles (small, fixed set).
- Timestamps stored as UTC (timezone-aware) via TIMESTAMP WITH TIME ZONE.
- Enums defined as PostgreSQL native ENUMs for type safety.
- Soft-delete / deactivation preferred over hard deletion for accountability.
- Large file contents stored on disk; only storage_key is in the database.
- Audit logs are append-only at the application level.
"""

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ── Helpers ──────────────────────────────────────────────────────
def _utcnow() -> datetime:
    return datetime.now(UTC)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ── Enums ────────────────────────────────────────────────────────
class CaseStatus(enum.StrEnum):
    open = "open"
    closed = "closed"
    archived = "archived"


class IngestionStatus(enum.StrEnum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ReviewStatus(enum.StrEnum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    corrected = "corrected"


class TemporalPrecision(enum.StrEnum):
    exact = "exact"
    approximate = "approximate"
    partial = "partial"
    range = "range"
    unknown = "unknown"


class JobStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class ApprovalStatus(enum.StrEnum):
    not_ready = "not_ready"
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    changes_requested = "changes_requested"


# ══════════════════════════════════════════════════════════════════
# Users & Authentication
# ══════════════════════════════════════════════════════════════════


class User(Base):
    """Application user. Passwords are stored as Argon2id hashes."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Small base64 data-URL avatar (client resizes to ~128px before upload)
    avatar: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # Relationships
    roles: Mapped[list["Role"]] = relationship(
        secondary="user_roles", back_populates="users", lazy="selectin"
    )
    sessions: Mapped[list["Session"]] = relationship(back_populates="user", cascade="all, delete")
    case_memberships: Mapped[list["CaseMembership"]] = relationship(
        back_populates="user", foreign_keys="CaseMembership.user_id"
    )

    @property
    def role_names(self) -> list[str]:
        return [r.name for r in self.roles]

    def has_role(self, role_name: str) -> bool:
        return role_name in self.role_names


class Role(Base):
    """Application role (admin, investigator, reviewer, viewer)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=True)

    users: Mapped[list["User"]] = relationship(
        secondary="user_roles", back_populates="roles", lazy="selectin"
    )


class UserRole(Base):
    """Many-to-many join table between users and roles."""

    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True
    )


class Session(Base):
    """Server-side session record. Token is stored as a SHA-256 hash."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="sessions")


# ══════════════════════════════════════════════════════════════════
# Cases
# ══════════════════════════════════════════════════════════════════


class Case(Base):
    """An investigation case grouping related evidence and events."""

    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    case_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[CaseStatus] = mapped_column(
        Enum(CaseStatus, name="case_status"), default=CaseStatus.open, nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # Relationships
    creator: Mapped["User"] = relationship(foreign_keys=[created_by])
    memberships: Mapped[list["CaseMembership"]] = relationship(back_populates="case")
    evidence_files: Mapped[list["EvidenceFile"]] = relationship(back_populates="case")
    events: Mapped[list["Event"]] = relationship(back_populates="case")
    entities: Mapped[list["Entity"]] = relationship(back_populates="case")


class CaseMembership(Base):
    """
    Explicit record granting a user access to a case.
    A user must have a membership to access any case resource.
    """

    __tablename__ = "case_memberships"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_role: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="viewer",
        comment=(
            "Role within this case (lead_investigator, investigator, reviewer, approver, viewer)"
        ),
    )
    granted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    # Relationships
    case: Mapped["Case"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="case_memberships", foreign_keys=[user_id])
    granter: Mapped["User"] = relationship(foreign_keys=[granted_by])

    __table_args__ = (UniqueConstraint("case_id", "user_id", name="uq_case_user"),)


# ══════════════════════════════════════════════════════════════════
# Evidence
# ══════════════════════════════════════════════════════════════════


class EvidenceFile(Base):
    """
    An uploaded evidence file. The original file is stored on disk
    at storage_key; only metadata is in the database.
    """

    __tablename__ = "evidence_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_name: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    media_type: Mapped[str] = mapped_column(String(200), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        Enum(IngestionStatus, name="ingestion_status"),
        default=IngestionStatus.pending,
        nullable=False,
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    # Relationships
    case: Mapped["Case"] = relationship(back_populates="evidence_files")
    uploader: Mapped["User"] = relationship(foreign_keys=[uploaded_by])
    extractions: Mapped[list["EvidenceExtraction"]] = relationship(back_populates="evidence")
    processing_jobs: Mapped[list["ProcessingJob"]] = relationship(back_populates="evidence")


class EvidenceExtraction(Base):
    """Extracted text and metadata from a processed evidence file."""

    __tablename__ = "evidence_extractions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidence_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extraction_version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    processor_version: Mapped[str] = mapped_column(String(100), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    artifact_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extraction_status: Mapped[str] = mapped_column(String(50), nullable=False, default="completed")
    warnings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    nlp_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    evidence: Mapped["EvidenceFile"] = relationship(back_populates="extractions")


# ══════════════════════════════════════════════════════════════════
# Entities
# ══════════════════════════════════════════════════════════════════


class Entity(Base):
    """A named entity extracted from case evidence (person, org, location, etc.)."""

    __tablename__ = "entities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    canonical_label: Mapped[str] = mapped_column(String(500), nullable=False)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship(back_populates="entities")
    event_links: Mapped[list["EventEntity"]] = relationship(back_populates="entity")


# ══════════════════════════════════════════════════════════════════
# Events & Timeline
# ══════════════════════════════════════════════════════════════════


class Event(Base):
    """
    A candidate event extracted from evidence.
    Events are proposed by the NLP pipeline and reviewed by humans.
    """

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, default="general")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, name="review_status"),
        default=ReviewStatus.pending,
        nullable=False,
        index=True,
    )
    extraction_method: Mapped[str] = mapped_column(
        String(100), nullable=False, default="rule_based"
    )
    extraction_version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0")
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    is_inferred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        Enum(ApprovalStatus, name="approval_status"),
        default=ApprovalStatus.not_ready,
        nullable=False,
        index=True,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # Relationships
    case: Mapped["Case"] = relationship(back_populates="events")
    times: Mapped[list["EventTime"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    sources: Mapped[list["EventSource"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    entity_links: Mapped[list["EventEntity"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class EventTime(Base):
    """
    Temporal information for an event.
    Keeps both the original expression and the normalized interpretation.
    Events with unknown dates retain precision='unknown' and null normalized fields.
    """

    __tablename__ = "event_times"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_time_expression: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    normalized_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    precision: Mapped[TemporalPrecision] = mapped_column(
        Enum(TemporalPrecision, name="temporal_precision"),
        default=TemporalPrecision.unknown,
        nullable=False,
    )
    normalization_status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unresolved"
    )

    event: Mapped["Event"] = relationship(back_populates="times")

    __table_args__ = (Index("ix_event_times_normalized", "normalized_start", "normalized_end"),)


class EventSource(Base):
    """
    Links an event to the exact source text in an evidence file.
    Preserves the quotation and character offsets for traceability.
    """

    __tablename__ = "event_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidence_files.id", ondelete="CASCADE"), nullable=False
    )
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message_identifier: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_quote: Mapped[str] = mapped_column(Text, nullable=False)

    event: Mapped["Event"] = relationship(back_populates="sources")
    evidence: Mapped["EvidenceFile"] = relationship()


class EventEntity(Base):
    """Many-to-many join between events and entities with a relationship label."""

    __tablename__ = "event_entities"

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), primary_key=True
    )
    relationship_label: Mapped[str] = mapped_column(
        "relationship", String(100), nullable=False, default="mentioned"
    )

    event: Mapped["Event"] = relationship(back_populates="entity_links")
    entity: Mapped["Entity"] = relationship(back_populates="event_links")


# ══════════════════════════════════════════════════════════════════
# Audit & Reporting
# ══════════════════════════════════════════════════════════════════


class AuditLog(Base):
    """
    Append-only application audit log.
    Records who did what, when, and the before/after state.

    Note: Application-level audit logs are not tamper-proof against
    administrators with direct database access. This is acknowledged
    as a limitation of this college research prototype.
    """

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    before_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id])


class ReportExport(Base):
    """Record of a generated report export."""

    __tablename__ = "report_exports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    generated_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    report_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parameters: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    case: Mapped["Case"] = relationship()
    generator: Mapped["User"] = relationship(foreign_keys=[generated_by])


class ProcessingJob(Base):
    """Background processing job for evidence ingestion and NLP."""

    __tablename__ = "processing_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidence_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    job_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status"), default=JobStatus.queued, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    evidence: Mapped["EvidenceFile"] = relationship(back_populates="processing_jobs")

    __table_args__ = (
        Index(
            "uq_processing_jobs_active_evidence",
            "evidence_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
    )


class EventStar(Base):
    """A per-user star (bookmark) marking an event as a key finding."""

    __tablename__ = "event_stars"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class EventComment(Base):
    """Investigator annotation attached to a specific timeline event."""

    __tablename__ = "event_comments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    author: Mapped["User | None"] = relationship(foreign_keys=[author_id])


class Notification(Base):
    """In-app notification delivered to a single user (audit-safe, per-user)."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(
        String(50), default="info", nullable=False
    )  # info | success | warning | error
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    user: Mapped["User"] = relationship()
