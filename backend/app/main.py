"""
TraceLine — Main FastAPI application.

This is the entry point for the backend. It:
1. Creates the FastAPI app with CORS and metadata.
2. Registers all API routers under /api/v1.
3. Provides a health-check endpoint.
4. Initializes storage directories on startup.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine

logger = logging.getLogger("traceline")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown logic."""
    # ── Startup ──────────────────────────────────────────────────
    logger.info("TraceLine %s starting up (env=%s)", settings.APP_VERSION, settings.ENVIRONMENT)

    # Ensure storage directories exist
    Path(settings.evidence_storage_path).mkdir(parents=True, exist_ok=True)
    Path(settings.exports_storage_path).mkdir(parents=True, exist_ok=True)

    yield

    # ── Shutdown ─────────────────────────────────────────────────
    logger.info("TraceLine shutting down.")
    engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "TraceLine — NLP-Powered Digital Evidence Timeline Generator. "
        "A college research prototype for organizing digital evidence into "
        "searchable chronological timelines using NLP."
    ),
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────
# In development, allow the Next.js dev server.
# In production, restrict to the actual frontend origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Health check ─────────────────────────────────────────────────

@app.get("/api/health")
def health_check():
    """Health check endpoint. Verifies the database is reachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception:
        db_status = "unreachable"

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "version": settings.APP_VERSION,
        "database": db_status,
    }


# ── Register routers ────────────────────────────────────────────
from app.api.v1.auth_routes import router as auth_router
from app.api.v1.user_routes import router as user_router, roles_router
from app.api.v1.case_routes import router as case_router
from app.api.v1.evidence_routes import router as evidence_router
from app.api.v1.timeline_routes import router as timeline_router
from app.api.v1.report_routes import router as report_router
from app.api.v1.search_routes import router as search_router
from app.api.v1.nlp_routes import router as nlp_router, demo_case_router

app.include_router(auth_router, prefix="/api/v1")
app.include_router(user_router, prefix="/api/v1")
app.include_router(roles_router, prefix="/api/v1")
app.include_router(case_router, prefix="/api/v1")
app.include_router(demo_case_router, prefix="/api/v1")
app.include_router(evidence_router, prefix="/api/v1")
app.include_router(timeline_router, prefix="/api/v1")
app.include_router(report_router, prefix="/api/v1")
app.include_router(search_router, prefix="/api/v1")
app.include_router(nlp_router, prefix="/api/v1")
