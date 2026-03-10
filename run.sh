#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"

export DATABASE_URL="sqlite+aiosqlite:///./dev.db"
export PYTHONPATH=.

# Seed the database if it doesn't exist
if [ ! -f "$DIR/backend/dev.db" ]; then
  echo "Seeding database..."
  (cd "$DIR/backend" && python3 scripts/seed_data.py)
fi

# Start backend
echo "Starting backend on :3001..."
(cd "$DIR/backend" && nohup python3 -m uvicorn app.main:app --host 0.0.0.0 --port 3001 > /tmp/agentforge-backend.log 2>&1) &

# Start frontend
echo "Starting frontend on :3000..."
(cd "$DIR/frontend" && nohup npx vite --host 0.0.0.0 --port 3000 > /tmp/agentforge-frontend.log 2>&1) &

echo "AgentForge running — backend :3001, frontend :3000"
echo "Logs: /tmp/agentforge-backend.log, /tmp/agentforge-frontend.log"
