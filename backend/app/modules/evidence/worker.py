"""Durable PostgreSQL-backed evidence processing worker."""

import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.db.models import JobStatus, ProcessingJob
from app.modules.evidence.service import EvidenceService

logger = logging.getLogger("traceline.evidence.worker")


def _claim_and_run(worker_id: str) -> bool:
    """Lease and execute one job. ``SKIP LOCKED`` supports multiple workers."""
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        stale_before = now - timedelta(seconds=settings.JOB_LEASE_SECONDS)
        job = db.execute(
            select(ProcessingJob)
            .where(
                ProcessingJob.attempts < settings.JOB_MAX_ATTEMPTS,
                or_(
                    ProcessingJob.status == JobStatus.queued,
                    (
                        (ProcessingJob.status == JobStatus.running)
                        & (ProcessingJob.locked_at < stale_before)
                    ),
                ),
            )
            .order_by(ProcessingJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        ).scalar_one_or_none()
        if not job:
            return False

        job.status = JobStatus.running
        job.started_at = job.started_at or now
        job.locked_at = now
        job.worker_id = worker_id
        job.attempts += 1
        job_id = job.id
        evidence_id = job.evidence_id
        actor_id = job.requested_by
        db.commit()
    finally:
        db.close()

    run_db = SessionLocal()
    try:
        EvidenceService(run_db).run_queued_job(job_id, evidence_id, actor_id)
    finally:
        run_db.close()
    return True


async def run_job_worker() -> None:
    """Continuously process durable jobs until application shutdown."""
    worker_id = uuid.uuid4().hex
    logger.info("Evidence worker %s started", worker_id)
    try:
        while True:
            try:
                worked = await asyncio.to_thread(_claim_and_run, worker_id)
            except Exception:
                logger.exception("Evidence worker %s encountered an unexpected error", worker_id)
                await asyncio.sleep(settings.JOB_POLL_INTERVAL_SECONDS)
                continue
            if not worked:
                await asyncio.sleep(settings.JOB_POLL_INTERVAL_SECONDS)
    except asyncio.CancelledError:
        logger.info("Evidence worker %s stopped", worker_id)
        raise
