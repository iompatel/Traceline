#!/bin/bash
# ─────────────────────────────────────────────────────────────
# TraceLine — one-command local development startup.
# Starts the FastAPI backend (:8000) and Next.js frontend (:3000).
# Both stop together with Ctrl+C.
#
#   ./dev.sh
# ─────────────────────────────────────────────────────────────
set -e
cd "$(dirname "$0")"

# Stop everything spawned by this script on exit or Ctrl+C.
trap 'echo ""; echo "Shutting down TraceLine…"; kill 0' EXIT INT TERM

if [ ! -d backend/.venv ]; then
  echo "✗ backend/.venv not found. Create it first:"
  echo "    cd backend && python3 -m venv .venv && .venv/bin/pip install -e ."
  exit 1
fi

echo "▶ Starting backend  → http://localhost:8000 (docs at /api/docs)"
(cd backend && .venv/bin/alembic upgrade head && \
  .venv/bin/uvicorn app.main:app --port 8000 --reload --no-server-header) &

echo "▶ Starting frontend → http://localhost:3000"
(cd frontend && npm run dev) &

wait
