"""
TraceLine — Main FastAPI application.

This is the entry point for the backend. It:
1. Creates the FastAPI app with CORS and metadata.
2. Registers all API routers under /api/v1.
3. Provides a health-check endpoint.
4. Initializes storage directories on startup.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.core.middleware import CSRFMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import user_rate_limit

logger = logging.getLogger("traceline")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown logic."""
    # ── Startup ──────────────────────────────────────────────────
    logger.info("TraceLine %s starting up (env=%s)", settings.APP_VERSION, settings.ENVIRONMENT)

    # Ensure storage directories exist
    Path(settings.evidence_storage_path).mkdir(parents=True, exist_ok=True)
    Path(settings.exports_storage_path).mkdir(parents=True, exist_ok=True)

    tasks: list[asyncio.Task] = []
    if settings.ENVIRONMENT != "testing":
        from app.core.maintenance import run_session_cleanup

        tasks.append(asyncio.create_task(run_session_cleanup()))
        if settings.JOB_WORKER_ENABLED:
            from app.modules.evidence.worker import run_job_worker

            tasks.append(asyncio.create_task(run_job_worker()))

    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        # ── Shutdown ─────────────────────────────────────────────
        logger.info("TraceLine shutting down.")
        engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "TraceLine — NLP-powered digital evidence timeline generator. "
        "Ingests multi-format evidence, extracts grounded candidate events, "
        "and builds verifiable chronological timelines with human review."
    ),
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)


# ── Global error handler: never leak internals to clients ─────────
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Return a generic 500 to the client; full details go to server logs only."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


# ── CORS ─────────────────────────────────────────────────────────
# In development, allow the Next.js dev server.
# In production, restrict to the actual frontend origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)
app.add_middleware(CSRFMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# ── Root & health check ──────────────────────────────────────────


@app.get("/")
def root():
    """Service banner for anyone hitting the backend origin directly."""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "NLP-Powered Digital Evidence Timeline Generator API",
        "frontend": "http://localhost:3000",
        "docs": "/api/docs" if settings.DEBUG else None,
        "health": "/api/health",
        "api_base": "/api/v1",
    }


@app.get("/api/health")
def health_check():
    """Health check endpoint. Verifies the database is reachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "unreachable"

    payload = {
        "status": "ok" if db_status == "connected" else "degraded",
        "version": settings.APP_VERSION,
        "database": db_status,
    }
    return JSONResponse(
        status_code=200 if db_status == "connected" else 503,
        content=payload,
    )


# ── Register routers ────────────────────────────────────────────
from app.api.v1.admin_routes import router as admin_router
from app.api.v1.analysis_routes import router as analysis_router
from app.api.v1.auth_routes import router as auth_router
from app.api.v1.case_routes import router as case_router
from app.api.v1.evidence_routes import router as evidence_router
from app.api.v1.nlp_routes import router as nlp_router
from app.api.v1.notification_routes import router as notification_router
from app.api.v1.report_routes import router as report_router
from app.api.v1.search_routes import router as search_router
from app.api.v1.timeline_routes import router as timeline_router
from app.api.v1.user_routes import roles_router
from app.api.v1.user_routes import router as user_router

app.include_router(auth_router, prefix="/api/v1")
app.include_router(user_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(roles_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(case_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(evidence_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(timeline_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(report_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(search_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(nlp_router, prefix="/api/v1")
app.include_router(notification_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(admin_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
app.include_router(analysis_router, prefix="/api/v1", dependencies=[Depends(user_rate_limit)])
