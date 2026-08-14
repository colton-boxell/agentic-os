#!/usr/bin/env bash
# gateway_health_watchdog.sh — detects a deadlocked `hermes gateway run`
# (active_agents stuck > 0 for a long time) and logs a loud alert.
#
# Why: on 2026-08-12 the gateway silently deadlocked processing a single
# Telegram message for 40+ minutes — the process stayed alive (so plain
# liveness checks like telegram_watchdog.sh's pgrep saw nothing wrong) and
# emitted zero log lines, zero errors. Nobody knew until a human noticed the
# bot hadn't replied. This watchdog polls the gateway's own runtime status
# for a stuck-in-progress turn instead of just checking the process exists.
#
# Deliberately alert-only, no auto-restart: a genuinely long legitimate task
# (a big research/build job) can also show active_agents>0 for a while, and
# killing that automatically would be worse than the problem this solves.
# A human (or the next Claude Code session, which should check this log)
# decides whether to intervene — see telegram-daemon-ops / gateway-ops notes.
#
# Cron: */10 * * * * (this file is idempotent — running it twice back to
# back is harmless; it only ever appends a log line and updates a tiny
# state file).
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
set -euo pipefail
source "$OS_ROOT/system/scripts/lib/common.sh"

STATE_FILE="${STATE_FILE:-$OS_ROOT/system/state/gateway_active_since}"
GATEWAY_STATE_JSON="${GATEWAY_STATE_JSON:-/opt/data/gateway_state.json}"
LOG="$OS_ROOT/system/logs/gateway_health_watchdog.log"

# Same thresholds Hermes itself uses for the gateway's own long-task
# notifications (config.yaml agent.gateway_timeout=1800,
# gateway_timeout_warning=900) plus margin: if Hermes's own 30-minute
# ceiling has already passed and active_agents is STILL >0, that ceiling
# demonstrably failed to fire — this is not "just slow", it's stuck.
WARN_AFTER_SECS=1200   # 20 min — heads-up, could still be legitimate
STUCK_AFTER_SECS=2100  # 35 min — past Hermes's own 30-min timeout; alarm

ts() { TZ=America/Edmonton date '+%Y-%m-%dT%H:%M:%S%z'; }
log() { echo "$(ts) [gateway_health_watchdog] $1" >> "$LOG"; }

mkdir -p "$(dirname "$STATE_FILE")" "$(dirname "$LOG")"

if [[ ! -r "$GATEWAY_STATE_JSON" ]]; then
  log "SKIP: $GATEWAY_STATE_JSON not readable (gateway not installed/started here?)"
  emit_event fetch skip "reason=state_file_unreadable"
  exit 0
fi

active_agents=$(python3 -c "
import json, sys
try:
    d = json.load(open('$GATEWAY_STATE_JSON'))
    print(int(d.get('active_agents', 0)))
except Exception:
    print(-1)
")

if [[ "$active_agents" == "-1" ]]; then
  log "SKIP: could not parse $GATEWAY_STATE_JSON"
  emit_event fetch skip "reason=parse_error"
  exit 0
fi

if [[ "$active_agents" -le 0 ]]; then
  # Idle/healthy — clear any prior tracking so the next active period
  # starts its own fresh timer.
  rm -f "$STATE_FILE"
  log "healthy (idle)"
  emit_event fetch ok "active_agents=0"
  exit 0
fi

now=$(date +%s)
if [[ ! -f "$STATE_FILE" ]]; then
  echo "$now" > "$STATE_FILE"
  log "gateway turn in progress (active_agents=$active_agents) — starting timer"
  emit_event fetch ok "active_agents=$active_agents elapsed=0"
  exit 0
fi

started=$(cat "$STATE_FILE" 2>/dev/null || echo "$now")
elapsed=$(( now - started ))

if (( elapsed >= STUCK_AFTER_SECS )); then
  log "ERROR: gateway turn has been active_agents=$active_agents for ${elapsed}s (>${STUCK_AFTER_SECS}s) — past Hermes's own gateway_timeout, this looks deadlocked, not slow. See project_telegram_daemon_dual_consumer memory for the manual recovery steps (SIGTERM, SIGKILL if unresponsive within 15s, then check/clear a stale lock in ~/.local/state/hermes/gateway-locks/ before restarting)."
  emit_event fetch error "active_agents=$active_agents elapsed=${elapsed}s stuck=true"
elif (( elapsed >= WARN_AFTER_SECS )); then
  log "WARNING: gateway turn has been active_agents=$active_agents for ${elapsed}s (>${WARN_AFTER_SECS}s) — could be a legitimate long task, watching."
  emit_event fetch ok "active_agents=$active_agents elapsed=${elapsed}s warn=true"
else
  emit_event fetch ok "active_agents=$active_agents elapsed=${elapsed}s"
fi
