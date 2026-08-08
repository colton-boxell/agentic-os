# common.sh — shared helpers for agentic OS automation scripts.
# Usage:  source /opt/data/agentic-os-root/system/scripts/lib/common.sh
# Provides: load_env, telegram_send, hermes_call_with_retry, with_lock

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
# WORKSPACE — home of all migrated projects (formerly the separate projects tree)
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
export OS_ROOT WORKSPACE

# ── Tool-call event stream (run id + emit_event) ────────────────────────────
# Every sourcing script gets a run id (Vera pre-sets AOS_RUN_ID/AOS_AGENT_ID via
# Popen env for launched agents; cron-launched scripts self-mint here) and an
# emit_event() helper that appends one JSON line per tool-call primitive to
# system/logs/events.jsonl. run_start/run_end bracket the whole script via an
# EXIT trap — scripts that set their own EXIT trap MUST chain _aos_emit_run_end
# (see header comment below on with_lock/hermes_call_with_retry for the pattern).
AOS_RUN_ID="${AOS_RUN_ID:-$(cat /proc/sys/kernel/random/uuid 2>/dev/null || python3 -c 'import uuid; print(uuid.uuid4())')}"
AOS_AGENT_ID="${AOS_AGENT_ID:-$(basename "${0%.sh}")}"
export AOS_RUN_ID AOS_AGENT_ID

_AOS_EVENTS_LOG="${OS_ROOT}/system/logs/events.jsonl"
_AOS_SEQ=0

# emit_event <op> <outcome> [detail]
#   op:      run_start | run_end | fetch | infer | emit | write | exec
#   outcome: ok | error | skip
#   detail:  free-form "key=value key2=value2" string (optional)
emit_event() {
  local op="$1" outcome="$2" detail="${3:-}"
  _AOS_SEQ=$((_AOS_SEQ + 1))
  mkdir -p "$(dirname "$_AOS_EVENTS_LOG")"
  AOS_RUN_ID="$AOS_RUN_ID" AOS_AGENT_ID="$AOS_AGENT_ID" AOS_OP="$op" \
    AOS_OUTCOME="$outcome" AOS_DETAIL="$detail" AOS_SEQ="$_AOS_SEQ" \
    python3 -c '
import json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.stdout.write(json.dumps({
    "ts": datetime.now(ZoneInfo("America/Edmonton")).isoformat(),
    "run_id": os.environ["AOS_RUN_ID"],
    "agent": os.environ["AOS_AGENT_ID"],
    "op": os.environ["AOS_OP"],
    "outcome": os.environ["AOS_OUTCOME"],
    "detail": os.environ.get("AOS_DETAIL", ""),
    "seq": int(os.environ["AOS_SEQ"]),
}) + "\n")
' >> "$_AOS_EVENTS_LOG" 2>/dev/null
  # ponytail: python3 fork per event is fine at agent-script call volumes (a
  # few dozen events/run); switch to a persistent writer if that ever changes.
}

# _aos_emit_run_end <exit_code> — called by the EXIT trap below. Scripts that
# register their own EXIT trap must chain this explicitly:
#   trap '_aos_emit_run_end $?; <your cleanup>' EXIT
_aos_emit_run_end() {
  local rc="${1:-0}"
  emit_event run_end "$([[ "$rc" == "0" ]] && echo ok || echo error)" "exit_code=$rc"
}

# AOS_RUN_STARTED — ownership sentinel. export makes it inherited by any child
# process that sources common.sh again (e.g. send_telegram.sh invoked as a
# subprocess by an alert path while AOS_RUN_ID/AOS_AGENT_ID are still in the
# env from the parent). Only the process that does NOT already have this set
# owns run_start/run_end for the run_id — an inherited run_id in a child must
# not re-emit run_start or re-install the run_end trap, or it will emit a
# second nested run_start/run_end pair (with its own seq starting at 1) and,
# worse, its run_end will prematurely close the parent's still-open run in
# the bridge's RunTracker (keyed by run_id alone).
if [[ -z "${AOS_RUN_STARTED:-}" ]]; then
  export AOS_RUN_STARTED=1
  emit_event run_start ok
  trap '_aos_emit_run_end $?' EXIT
fi

# load_env [file] — export every var in an env file (default /opt/data/.env)
load_env() {
  local file="${1:-/opt/data/.env}"
  [[ -r "$file" ]] || { echo "[common] ERROR: env file unreadable: $file" >&2; return 1; }
  set -a
  # shellcheck disable=SC1090
  source "$file"
  set +a
}

# _telegram_token — canonical token lookup: channel env first, /opt/data/.env fallback
_telegram_token() {
  local f
  for f in /opt/data/home/.claude/channels/telegram/.env /opt/data/.env; do
    if [[ -r "$f" ]]; then
      local tok
      tok=$(grep -m1 '^TELEGRAM_BOT_TOKEN=' "$f" | cut -d= -f2- | tr -d '[:space:]')
      [[ -n "$tok" ]] && { echo "$tok"; return 0; }
    fi
  done
  return 1
}

# telegram_send "message" — send to the household chat; retries once; nonzero on failure
telegram_send() {
  local msg="${1:-}" chat_id="${TELEGRAM_CHAT_ID:-6642482228}"
  [[ -n "$msg" ]] || { echo "[common] telegram_send: empty message" >&2; return 1; }
  local token
  token=$(_telegram_token) || { echo "[common] telegram_send: no bot token found" >&2; return 1; }
  local payload
  payload=$(TG_CHAT="$chat_id" python3 -c 'import json,os,sys; print(json.dumps({"chat_id": os.environ["TG_CHAT"], "text": sys.stdin.read()}))' <<< "$msg") || return 1
  local resp attempt http_code
  resp=$(umask 077 && mktemp -t telegram_send_resp.XXXXXX) || return 1
  for attempt in 1 2; do
    http_code=$(curl -s -o "$resp" -w "%{http_code}" --max-time 30 \
      -X POST "https://api.telegram.org/bot${token}/sendMessage" \
      -H "Content-Type: application/json" -d "$payload") || http_code="000"
    if [[ "$http_code" == "200" ]]; then
      rm -f "$resp"
      return 0
    fi
    echo "[common] telegram_send: HTTP $http_code (attempt $attempt/2)" >&2
    [[ $attempt -lt 2 ]] && sleep 10
  done
  cat "$resp" >&2 2>/dev/null
  rm -f "$resp"
  return 1
}

# telegram_send_document <file_path> [caption] — send a file (e.g. PDF); retries once
telegram_send_document() {
  local file="${1:-}" caption="${2:-}" chat_id="${TELEGRAM_CHAT_ID:-6642482228}"
  [[ -n "$file" && -r "$file" ]] || { echo "[common] telegram_send_document: unreadable file: $file" >&2; return 1; }
  local token
  token=$(_telegram_token) || { echo "[common] telegram_send_document: no bot token found" >&2; return 1; }
  local resp attempt http_code
  resp=$(umask 077 && mktemp -t telegram_send_doc_resp.XXXXXX) || return 1
  for attempt in 1 2; do
    http_code=$(curl -s -o "$resp" -w "%{http_code}" --max-time 60 \
      -X POST "https://api.telegram.org/bot${token}/sendDocument" \
      -F "chat_id=${chat_id}" -F "caption=${caption}" -F "document=@${file}") || http_code="000"
    if [[ "$http_code" == "200" ]]; then
      rm -f "$resp"
      return 0
    fi
    echo "[common] telegram_send_document: HTTP $http_code (attempt $attempt/2)" >&2
    [[ $attempt -lt 2 ]] && sleep 10
  done
  cat "$resp" >&2 2>/dev/null
  rm -f "$resp"
  return 1
}

# hermes_call_with_retry <max_attempts> <timeout_s> <sleep_s> -- <cmd...>
# Runs <cmd> up to max_attempts times under timeout. Echoes stdout ONLY on a
# zero exit — partial output from failed attempts is discarded, never returned.
# Returns 0 on first success, 1 after all attempts fail.
hermes_call_with_retry() {
  local max="$1" tmo="$2" pause="$3"; shift 3
  [[ "${1:-}" == "--" ]] && shift
  local attempt=0 out rc
  while [[ $attempt -lt $max ]]; do
    attempt=$((attempt + 1))
    if out=$(timeout "$tmo" "$@"); then
      printf '%s\n' "$out"
      return 0
    else
      rc=$?
    fi
    echo "[common] hermes attempt $attempt/$max failed (exit $rc, ${#out} chars of partial output discarded)" >&2
    [[ $attempt -lt $max ]] && sleep "$pause"
  done
  return 1
}

# with_lock <name> — take an exclusive non-blocking lock for the caller's lifetime.
# Exits 0 (skip, not error) if another instance already holds it.
with_lock() {
  local name="$1"
  mkdir -p "${OS_ROOT}/system/locks"
  exec 9>"${OS_ROOT}/system/locks/${name}.lock"
  if ! flock -n 9; then
    echo "[common] ${name}: another instance is running — skipping this run"
    exit 0
  fi
}
