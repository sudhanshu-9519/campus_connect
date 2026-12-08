#!/usr/bin/env bash
# One-time local setup on macOS/Linux. Run from the project root:  bash scripts/setup.sh
# Safe to re-run: it reuses the venv, migrates, and re-seeds without duplicates.
set -euo pipefail
cd "$(dirname "$0")/.."

[ -x venv/bin/python ] || { echo "Creating Python virtual environment..."; python3 -m venv venv; }
echo "Installing backend dependencies..."
venv/bin/python -m pip install --disable-pip-version-check -q -r backend/requirements.txt
[ -f backend/.env ] || { cp backend/.env.example backend/.env; echo "Created backend/.env from .env.example"; }

(cd backend && ../venv/bin/python -m alembic upgrade head && ../venv/bin/python -m app.seed --demo-docs)

echo "Installing frontend dependencies..."
(cd frontend && npm ci --no-audit --no-fund)

echo
echo "Setup complete. Start the app with:  bash scripts/dev.sh"
