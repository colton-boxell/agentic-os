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
  # Full-path fixed-string match: a recycled pid whose cmdline merely mentions
  # "daemon.py" (any shell, editor, or sibling daemon) must not read as alive.
  # Post-mortem 2026-07-17: substring match kept a dead Ren "alive" Jul 14-16.
  if kill -0 "$PID" 2>/dev/null \
      && grep -qx "python3" "/proc/$PID/comm" 2>/dev/null \
      && tr '\0' ' ' < "/proc/$PID/cmdline" 2>/dev/null | grep -qF "$DAEMON"; then
    # Alive is necessary but not sufficient: a running process keeps its
    # source loaded in memory from when it started, so an edit to daemon.py
    # after that never takes effect until something restarts it. A process
    # started before the file's current mtime is serving stale code and must
    # be treated the same as dead. Post-mortem 2026-08-16: the "rename agents"
    # refactor changed the daemon's hardcoded inbox path; the already-running
    # process (started Aug 12) kept polling the old, now-nonexistent
    # directory for two days with zero errors — it read as healthy the whole
    # time because this check only ever asked "is a process alive."
    # /proc/$PID's own mtime is not process-start time (it's touched on
    # every stat), so read the real start time via ps.
    PROC_START_EPOCH=$(date -d "$(ps -o lstart= -p "$PID")" +%s 2>/dev/null || echo 0)
    FILE_MTIME_EPOCH=$(stat -c %Y "$DAEMON" 2>/dev/null || echo 0)
    if [[ "$FILE_MTIME_EPOCH" -le "$PROC_START_EPOCH" ]]; then
      exit 0
    fi
    _log "WARN" "Stale code (pid $PID started before daemon.py's last edit); restarting daemon"
    kill "$PID" 2>/dev/null
    for i in $(seq 1 10); do
      kill -0 "$PID" 2>/dev/null || break
      sleep 1
    done
    kill -0 "$PID" 2>/dev/null && kill -9 "$PID" 2>/dev/null
    rm -f "$PIDFILE"
  else
    _log "WARN" "Stale/imposter pidfile (pid $PID not the Ren daemon); restarting daemon"
    rm -f "$PIDFILE"
  fi
fi

# Cron's PATH (/usr/bin:/bin) doesn't include /usr/local/bin, where crwl
# (crawl4ai's CLI) lives — the daemon's Firecrawl-fallback scrape silently
# no-ops with "[Errno 2] No such file or directory: 'crwl'" without this.
# Post-mortem 2026-09-05: this went unnoticed for ~6 weeks because Firecrawl
# itself was also down (402 Payment Required), so both scrape layers failed
# together and every non-RSS SCRAPE_URLS fetch just silently returned empty.
export PATH="/usr/local/bin:${PATH}"

# Extract API keys without executing the env file (sourcing it under
# set -u dies on raw $ characters in other values)
_env_key() {
  grep -E "^$1=" /opt/data/.env 2>/dev/null | head -1 | cut -d= -f2- \
    | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//" || true
}
if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  OPENROUTER_API_KEY=$(_env_key OPENROUTER_API_KEY); export OPENROUTER_API_KEY
fi
if [[ -z "${FIRECRAWL_API_KEY:-}" ]]; then
  FIRECRAWL_API_KEY=$(_env_key FIRECRAWL_API_KEY); export FIRECRAWL_API_KEY
fi

if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  _log "WARN" "OPENROUTER_API_KEY not found in env or /opt/data/.env; starting anyway (Ren will defer requests)"
fi

nohup python3 "$DAEMON" > /dev/null 2>&1 &
echo $! > "$PIDFILE"
_log "INFO" "Ren daemon started (pid $!)"
