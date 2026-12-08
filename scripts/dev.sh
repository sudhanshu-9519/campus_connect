#!/usr/bin/env bash
# Start backend and frontend together; Ctrl+C stops both.  bash scripts/dev.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ -x venv/bin/python ] || { echo "Run scripts/setup.sh first." >&2; exit 1; }

(cd backend && exec ../venv/bin/python -m uvicorn app.main:app --reload --port 8000) &
BACKEND_PID=$!
trap 'kill "$BACKEND_PID" 2>/dev/null' EXIT
echo "Frontend: http://localhost:5173  - sign in with admin@campus.local / Admin@1234"
cd frontend && npm run dev
