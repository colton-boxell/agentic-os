#!/usr/bin/env bash
# telegram_watchdog.sh — ensures telegram_daemon.py is running; starts if not.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery).
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
set -euo pipefail

DAEMON="${OS_ROOT}/system/scripts/telegram_daemon.py"
LOG="${OS_ROOT}/system/logs/telegram_daemon.log"
PY="/opt/hermes/venv/bin/python"
[[ -x "$PY" ]] || PY="/usr/bin/python3"
TAG="[telegram_watchdog]"

if pgrep -f "telegram_daemon.py" > /dev/null 2>&1; then
    echo "$TAG daemon healthy"
    exit 0
fi

echo "$TAG daemon not running — starting"
HOME=/opt/data/home OS_ROOT="$OS_ROOT" nohup "$PY" "$DAEMON" >> "$LOG" 2>&1 &
sleep 2
if pgrep -f "telegram_daemon.py" > /dev/null 2>&1; then
    echo "$TAG daemon started"
    exit 0
fi
echo "$TAG ERROR: daemon failed to start" >&2
exit 1
