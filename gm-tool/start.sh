#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDFILE="$DIR/gm-tool.pid"
LOGFILE="$DIR/gm-tool.log"

HOST="${GM_TOOL_HOST:-127.0.0.1}"
PORT="${GM_TOOL_PORT:-8088}"
PGHOST="${PGHOST:-127.0.0.1}"
PGPORT="${PGPORT:-5432}"

if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "[gm-tool] Already running (PID $(cat "$PIDFILE")) on http://${HOST}:${PORT}"
  exit 0
fi

if ! pg_isready -h "$PGHOST" -p "$PGPORT" >/dev/null 2>&1; then
  echo "[gm-tool] ERROR: PostgreSQL on ${PGHOST}:${PGPORT} is not ready." >&2
  exit 1
fi

echo "[gm-tool] Starting read-only GM tool on ${HOST}:${PORT} (DB ${PGHOST}:${PGPORT})..."
GM_TOOL_HOST="$HOST" GM_TOOL_PORT="$PORT" PGHOST="$PGHOST" PGPORT="$PGPORT" \
  nohup python3 "$DIR/server.py" >"$LOGFILE" 2>&1 </dev/null &
PID=$!
echo "$PID" >"$PIDFILE"

for _ in $(seq 1 30); do
  if ! kill -0 "$PID" 2>/dev/null; then
    echo "[gm-tool] ERROR: Process exited early. Log:" >&2
    cat "$LOGFILE" >&2
    rm -f "$PIDFILE"
    exit 1
  fi
  if curl -fsS "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1; then
    echo "[gm-tool] Ready (PID $PID): http://${HOST}:${PORT}"
    exit 0
  fi
  sleep 0.5
done

echo "[gm-tool] ERROR: Timed out waiting for http://127.0.0.1:${PORT}/api/health" >&2
cat "$LOGFILE" >&2
exit 1
