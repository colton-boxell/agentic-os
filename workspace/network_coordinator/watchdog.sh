#!/bin/bash
set -euo pipefail

# Ren daemon watchdog — starts daemon.py if not running.
# Cron: @reboot and every 10 minutes (same pattern as Mercurial bridge).
# stdout/stderr go to /dev/null: the daemon logs to
# system/logs/network_coordinator.log via its own rotating handler; piping
# stdout into the same file duplicates every line.

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
DAEMON="${OS_ROOT}/workspace/network_coordinator/daemon.py"
LOG_FILE="${OS_ROOT}/system/logs/ren_watchdog.log"

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

_log() {
  echo "[$(date -Iseconds)] [$1] [ren_watchdog] $2" >> "$LOG_FILE"
}

# Pidfile check (pgrep -f is unreliable here: any process whose command line
# mentions the daemon path — e.g. an editor or shell — would suppress a start)
PIDFILE="${OS_ROOT}/workspace/network_coordinator/daemon.pid"
if [[ -f "$PIDFILE" ]]; then
  PID=$(cat "$PIDFILE")
  if kill -0 "$PID" 2>/dev/null && grep -q "daemon.py" "/proc/$PID/cmdline" 2>/dev/null; then
    exit 0
  fi
  _log "WARN" "Stale pidfile (pid $PID gone); restarting daemon"
  rm -f "$PIDFILE"
fi

# Extract the API key without executing the env file (sourcing it under
# set -u dies on raw $ characters in other values)
if [[ -z "${OPENROUTER_API_KEY:-}" && -f /opt/data/.env ]]; then
  OPENROUTER_API_KEY=$(grep -E '^OPENROUTER_API_KEY=' /opt/data/.env | head -1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//")
  export OPENROUTER_API_KEY
fi

if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  _log "WARN" "OPENROUTER_API_KEY not found in env or /opt/data/.env; starting anyway (Ren will defer requests)"
fi

nohup python3 "$DAEMON" > /dev/null 2>&1 &
echo $! > "$PIDFILE"
_log "INFO" "Ren daemon started (pid $!)"
