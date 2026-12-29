#!/usr/bin/env bash
# Sets up Python, builds the frontend when its source is newer than the last build,
# then serves everything on http://localhost:8000
set -e
cd "$(dirname "$0")"
if [ ! -f .venv/feederflex-installed.txt ] || [ backend/requirements.lock -nt .venv/feederflex-installed.txt ]; then
  [ -d .venv ] || python3 -m venv .venv
  .venv/bin/pip install -q -r backend/requirements.lock
  date > .venv/feederflex-installed.txt
fi
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend/src -newer frontend/dist/index.html -type f | head -1)" ]; then
  (cd frontend && npm install --silent && npm run build)
fi
cd backend
exec ../.venv/bin/python run.py
