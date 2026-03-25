#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  stop.sh  —  Gracefully stop the background bot
# ─────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/bot.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "No PID file found. Bot may not be running."
    exit 0
fi

PID=$(cat "$PID_FILE")
if kill -0 "$PID" 2>/dev/null; then
    kill -TERM "$PID"
    echo "✅ Stop signal sent to bot (PID $PID)"
    # Wait up to 5s for clean shutdown
    for i in $(seq 1 5); do
        sleep 1
        kill -0 "$PID" 2>/dev/null || break
    done
    kill -0 "$PID" 2>/dev/null && kill -KILL "$PID" && echo "Force-killed."
else
    echo "Bot process $PID is not running."
fi

rm -f "$PID_FILE"
echo "Done."
