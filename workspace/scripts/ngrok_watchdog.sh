#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# ngrok_watchdog.sh — ensures ngrok tunnel to :5180 is running; starts it if not.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery)

LOG="$OS_ROOT/system/logs/ngrok_watchdog.log"
NGROK_LOG="$OS_ROOT/system/logs/ngrok.log"

ts() { TZ=America/Edmonton date '+%Y-%m-%dT%H:%M:%S%z'; }

if pgrep -f "ngrok http 5180" > /dev/null 2>&1; then
  echo "$(ts) healthy" >> "$LOG"
  exit 0
fi

echo "$(ts) ngrok not running — starting" >> "$LOG"
HOME=/opt/data/home nohup /usr/local/bin/ngrok http 5180 --log=stdout >> "$NGROK_LOG" 2>&1 &
sleep 3

if pgrep -f "ngrok http 5180" > /dev/null 2>&1; then
  echo "$(ts) started ok (pid $(pgrep -f 'ngrok http 5180'))" >> "$LOG"
else
  echo "$(ts) ERROR: failed to start ngrok" >> "$LOG"
  exit 1
fi
