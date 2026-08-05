#!/usr/bin/env bash
# raw_watch_watchdog.sh — ensures raw_watch_daemon.sh is running; starts it if not.
# Cron: @reboot sleep 55 (initial start) + */10 * * * * (crash recovery)
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
PROJ_DIR="$OS_ROOT/workspace/accounting_and_forecast_new"
DAEMON="$PROJ_DIR/scripts/raw_watch_daemon.sh"
LOG_FILE="$PROJ_DIR/logs/raw_watch_daemon.log"
LOG_TAG="[raw_watch_watchdog]"
PID_FILE="/tmp/finance_raw_watch_daemon.pid"

mkdir -p "$PROJ_DIR/logs"

if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "$LOG_TAG daemon healthy (pid $(cat "$PID_FILE"))" >> "$LOG_FILE"
    exit 0
fi

echo "$LOG_TAG daemon not running — starting ($(date '+%F %T'))" >> "$LOG_FILE"
nohup "$DAEMON" >> "$LOG_FILE" 2>&1 &
disown

sleep 1
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "$LOG_TAG daemon started (pid $(cat "$PID_FILE"))" >> "$LOG_FILE"
else
    echo "$LOG_TAG ERROR: daemon failed to start" >&2
    exit 1
fi
