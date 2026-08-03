#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# webhook_gate_watchdog.sh — ensures server/webhook-gate.mjs is running.
# This is the ONLY process a public tunnel may point at (see n8n_tunnel.sh) —
# it forwards /webhook/* and /webhook-test/* to n8n and 404s everything else,
# so n8n's editor/REST API/login never get exposed publicly.
# Cron: @reboot sleep 40 (initial start) + */10 * * * * (crash recovery)
set -euo pipefail

GATE_MJS="$OS_ROOT/workspace/mercurial_dashboard/server/webhook-gate.mjs"
GATE_LOG="$OS_ROOT/system/logs/webhook_gate.log"
LOG_TAG="[webhook_gate_watchdog]"

# No dedicated health endpoint (the gate itself 404s unrecognized paths by
# design) — any HTTP response at all means the process is up. --max-time
# bounds a hung connection; we don't use -f since even a 404 proves it's alive.
if curl -s -o /dev/null --max-time 3 http://127.0.0.1:5688/ 2>/dev/null; then
    echo "$LOG_TAG gate healthy on :5688" >> "$GATE_LOG"
    exit 0
fi

echo "$LOG_TAG gate not responding — starting" >> "$GATE_LOG"
HOME=/opt/data/home nohup /usr/bin/node "$GATE_MJS" >> "$GATE_LOG" 2>&1 &

for i in $(seq 1 10); do
    sleep 1
    if curl -s -o /dev/null --max-time 2 http://127.0.0.1:5688/ 2>/dev/null; then
        echo "$LOG_TAG gate started (${i}s)" >> "$GATE_LOG"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: gate failed to start within 10s" >&2
exit 1
