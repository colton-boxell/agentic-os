#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# bridge_watchdog.sh — ensures agentic-bridge is running; starts it if not.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery)
set -euo pipefail

BRIDGE_MJS="${WORKSPACE}/mercurial_dashboard/server/agentic-bridge.mjs"
BRIDGE_LOG="/opt/data/agentic-os-root/system/logs/mercurial_bridge.log"
LOG_TAG="[bridge_watchdog]"

# Check if bridge is already responding
if curl -sf --max-time 3 http://127.0.0.1:8787/api/health > /dev/null 2>&1; then
    echo "$LOG_TAG bridge healthy on :8787"
    exit 0
fi

echo "$LOG_TAG bridge not responding — starting"
HOME=/opt/data/home nohup /usr/bin/node "$BRIDGE_MJS" \
    >> "$BRIDGE_LOG" 2>&1 &

# Wait up to 10s for it to come up
for i in $(seq 1 10); do
    sleep 1
    if curl -sf --max-time 2 http://127.0.0.1:8787/api/health > /dev/null 2>&1; then
        echo "$LOG_TAG bridge started (${i}s)"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: bridge failed to start within 10s" >&2
exit 1
