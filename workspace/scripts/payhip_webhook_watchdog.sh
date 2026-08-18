#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# payhip_webhook_watchdog.sh — ensures the Payhip sale-webhook receiver is
# running; starts it if not.
#
# Why: the receiver only had a one-shot @reboot cron line. @reboot fires on
# an actual boot, not on a crontab edit — if the entry is (re)installed
# while cron is already running (as happened 2026-08-16, box last booted
# 2026-08-12), it silently never starts, with nothing to notice or recover
# it. This mirrors bridge_watchdog.sh's pattern: @reboot for the initial
# start, this recurring check for crash recovery / missed-boot recovery.
#
# Cron: @reboot (initial start) + */10 * * * * (crash/missed-boot recovery)
set -euo pipefail
source "$OS_ROOT/system/scripts/lib/common.sh"

WEBHOOK_PY="${WORKSPACE}/research_synthesis/tools/payhip_webhook.py"
WEBHOOK_LOG="$OS_ROOT/system/logs/payhip_webhook.log"
LOG_TAG="[payhip_webhook_watchdog]"

if curl -sf --max-time 3 http://127.0.0.1:9241/health > /dev/null 2>&1; then
    echo "$LOG_TAG webhook healthy on :9241"
    emit_event fetch ok "port=9241 status=healthy"
    exit 0
fi

echo "$LOG_TAG webhook not responding — starting"
emit_event fetch ok "port=9241 status=down_restarting"
nohup python3 "$WEBHOOK_PY" \
    >> "$WEBHOOK_LOG" 2>&1 &

for i in $(seq 1 10); do
    sleep 1
    if curl -sf --max-time 2 http://127.0.0.1:9241/health > /dev/null 2>&1; then
        echo "$LOG_TAG webhook started (${i}s)"
        emit_event write ok "port=9241 status=started elapsed=${i}s"
        exit 0
    fi
done

echo "$LOG_TAG ERROR: webhook failed to start within 10s" >&2
emit_event write error "port=9241 status=start_failed"
exit 1
