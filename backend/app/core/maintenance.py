"""Periodic database housekeeping tasks."""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import delete

from app.core.config import settings
from app.core.database import SessionLocal
from app.db.models import Session as SessionModel

logger = logging.getLogger("traceline.maintenance")


def _delete_expired_sessions() -> int:
    db = SessionLocal()
    try:
        result = db.execute(
            delete(SessionModel).where(SessionModel.expires_at <= datetime.now(UTC))
        )
        db.commit()
        return int(getattr(result, "rowcount", 0) or 0)
    finally:
        db.close()


async def run_session_cleanup() -> None:
    """Remove expired server-side sessions for the life of the process."""
    try:
        while True:
            try:
                removed = await asyncio.to_thread(_delete_expired_sessions)
                if removed:
                    logger.info("Removed %d expired sessions", removed)
            except Exception:
                logger.exception("Expired-session cleanup failed")
            await asyncio.sleep(settings.SESSION_CLEANUP_INTERVAL_SECONDS)
    except asyncio.CancelledError:
        raise
