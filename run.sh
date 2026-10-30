#!/usr/bin/env bash
# Builds the frontend if needed, then serves everything on http://localhost:8000
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r backend/requirements.txt
fi
if [ ! -d frontend/dist ]; then
  (cd frontend && npm install --silent && npm run build)
fi
cd backend
exec ../.venv/bin/python run.py
