#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDFILE="$DIR/gm-tool.pid"

if [[ ! -f "$PIDFILE" ]]; then
  echo "[gm-tool] Not running (no pidfile)."
  exit 0
fi

PID="$(cat "$PIDFILE")"
if kill -0 "$PID" 2>/dev/null; then
  echo "[gm-tool] Stopping PID $PID..."
  kill -TERM "$PID"
  for _ in $(seq 1 20); do
    if ! kill -0 "$PID" 2>/dev/null; then
      break
    fi
    sleep 0.5
  done
  if kill -0 "$PID" 2>/dev/null; then
    echo "[gm-tool] Force killing PID $PID..."
    kill -KILL "$PID" || true
  fi
  echo "[gm-tool] Stopped."
else
  echo "[gm-tool] PID $PID not running."
fi

rm -f "$PIDFILE"
