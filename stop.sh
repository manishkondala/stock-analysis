#!/usr/bin/env bash
# Stop the StockLab backend (uvicorn:8765) and frontend (vite:5173).
set -u

BACKEND_PORT=8765
FRONTEND_PORT=5173

stopped_any=0

stop_port() {
  local port="$1"
  local label="$2"
  local pids
  pids=$(lsof -ti TCP:"$port" -sTCP:LISTEN 2>/dev/null || true)
  if [[ -z "$pids" ]]; then
    echo "[stop] nothing listening on :$port ($label)"
    return
  fi
  echo "[stop] $label on :$port → killing $pids"
  kill $pids 2>/dev/null || true
  for _ in 1 2 3 4 5; do
    sleep 0.4
    pids=$(lsof -ti TCP:"$port" -sTCP:LISTEN 2>/dev/null || true)
    [[ -z "$pids" ]] && { stopped_any=1; return; }
  done
  echo "[stop] still alive, sending SIGKILL → $pids"
  kill -9 $pids 2>/dev/null || true
  stopped_any=1
}

stop_port "$BACKEND_PORT" "backend"
stop_port "$FRONTEND_PORT" "frontend"

# Catch any orphaned start.sh / uvicorn / vite processes too.
pkill -f "uvicorn main:app" 2>/dev/null && echo "[stop] killed lingering uvicorn" || true
pkill -f "node.*vite" 2>/dev/null && echo "[stop] killed lingering vite" || true
pkill -f "stock_analysis/start.sh" 2>/dev/null && echo "[stop] killed lingering start.sh" || true

if [[ "$stopped_any" -eq 1 ]]; then
  echo "[stop] done."
else
  echo "[stop] nothing to do."
fi
