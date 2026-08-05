#!/usr/bin/env bash
# omniroute_watchdog.sh — ensures OmniRoute (loopback inference proxy, :20128) is running.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery — no other supervisor watches it)

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
LOG="$OS_ROOT/system/logs/omniroute_watchdog.log"

ts() { TZ=America/Edmonton date '+%Y-%m-%dT%H:%M:%S%z'; }

if bash "$OS_ROOT/system/scripts/omniroute_health.sh" > /dev/null 2>&1; then
  echo "$(ts) healthy" >> "$LOG"
  exit 0
fi

echo "$(ts) unhealthy — restarting via omniroute_setup.sh" >> "$LOG"
if bash "$OS_ROOT/system/scripts/omniroute_setup.sh" --skip-cron --skip-smoke >> "$LOG" 2>&1; then
  echo "$(ts) restarted ok" >> "$LOG"
else
  echo "$(ts) ERROR: omniroute_setup.sh failed to restart OmniRoute" >> "$LOG"
  exit 1
fi
