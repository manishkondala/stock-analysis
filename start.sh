#!/usr/bin/env bash
# Launch backend (uvicorn:8765) + frontend (vite:5173) together.
# Ctrl-C stops both.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT=8765
FRONTEND_PORT=5173

if [[ ! -d "$ROOT/backend/venv" ]]; then
  echo "[setup] creating Python venv..."
  python3 -m venv "$ROOT/backend/venv"
  "$ROOT/backend/venv/bin/pip" install --upgrade pip -q
  "$ROOT/backend/venv/bin/pip" install -r "$ROOT/backend/requirements.txt"
fi

if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
  echo "[setup] installing frontend deps..."
  npm install --prefix "$ROOT/frontend"
fi

cleanup() {
  echo
  echo "[stop] shutting down..."
  [[ -n "${BACK_PID:-}" ]] && kill "$BACK_PID" 2>/dev/null || true
  [[ -n "${FRONT_PID:-}" ]] && kill "$FRONT_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[backend] uvicorn on :$BACKEND_PORT"
(
  cd "$ROOT/backend"
  source venv/bin/activate
  exec uvicorn main:app --host 127.0.0.1 --port "$BACKEND_PORT" --log-level info
) &
BACK_PID=$!

echo "[frontend] vite on :$FRONTEND_PORT"
(
  cd "$ROOT/frontend"
  exec npm run dev -- --port "$FRONTEND_PORT" --host 127.0.0.1
) &
FRONT_PID=$!

echo
echo "  ✓ Backend  http://127.0.0.1:$BACKEND_PORT"
echo "  ✓ Frontend http://127.0.0.1:$FRONTEND_PORT"
echo "  (Ctrl-C to stop both)"
echo

wait
