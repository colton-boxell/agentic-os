#!/usr/bin/env bash
# frontend_watchdog.sh — ensures frontend server is running; starts it if not.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery)
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
FRONTEND_MJS="${WORKSPACE}/mercurial_dashboard/server/frontend-server.mjs"
FRONTEND_LOG="/opt/data/agentic-os-root/system/logs/mercurial_frontend.log"
LOG_TAG="[frontend_watchdog]"

# Check if frontend is already responding
if curl -sf --max-time 2 http://127.0.0.1:5180/ > /dev/null 2>&1; then
    echo "$LOG_TAG frontend healthy on :5180"
    exit 0
fi

echo "$LOG_TAG frontend not responding — starting"
HOME=/opt/data/home nohup /usr/bin/node "$FRONTEND_MJS" \
    >> "$FRONTEND_LOG" 2>&1 &

# Wait up to 10s for it to come up
for i in $(seq 1 10); do
    sleep 1
    if curl -sf --max-time 2 http://127.0.0.1:5180/ > /dev/null 2>&1; then
        echo "$LOG_TAG frontend started (${i}s)"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: frontend failed to start within 10s" >&2
exit 1
