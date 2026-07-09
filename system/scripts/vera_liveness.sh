#!/usr/bin/env bash
# vera_liveness.sh — alert via Telegram if Vera hasn't logged in MAX_AGE_HOURS.
# Run on @reboot (catches post-outage) and every 4 hours (catches drift).
set -euo pipefail

export HERMES_HOME="${HERMES_HOME:-/opt/data}"
export OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
SCRIPTS="${OS_ROOT}/system/scripts"
LOG="${OS_ROOT}/system/logs/vera.log"
LIVENESS_LOG="${OS_ROOT}/system/logs/liveness.log"
MAX_AGE_HOURS="${1:-2}"
TS="$(date -Iseconds)"

log() { echo "${TS} [liveness] $*" | tee -a "$LIVENESS_LOG"; }

if [[ ! -f "$LOG" ]]; then
  log "WARN vera.log missing — Vera may never have run on this host"
  "${SCRIPTS}/send_telegram.sh" "⚠ Vera liveness: vera.log missing on $(hostname). Cron may not have run yet."
  exit 0
fi

# Age in seconds of the last modification to vera.log
AGE_SECS=$(( $(date +%s) - $(stat -c %Y "$LOG") ))
AGE_HOURS=$(( AGE_SECS / 3600 ))

if (( AGE_SECS > MAX_AGE_HOURS * 3600 )); then
  log "ALERT vera.log last modified ${AGE_HOURS}h ago — Vera may be stalled"
  "${SCRIPTS}/send_telegram.sh" "⚠ Vera liveness alert: last pass was ${AGE_HOURS}h ago (threshold: ${MAX_AGE_HOURS}h). Check cron on $(hostname)."
else
  log "OK vera.log age ${AGE_HOURS}h — within threshold"
fi
