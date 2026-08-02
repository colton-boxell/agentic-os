#!/usr/bin/env bash
# board_gateway.sh — Board approval gateway for the Agentic OS file bus.
#
# Mirrors unhandled system/bus/board/inbox/ request messages to Colton's Telegram
# as short approval cards. Parses reply files (or stdin in dry-run) for
# "approve <id>" / "no <id>" and writes a verdict message threaded to the request.
# Aged-out requests apply the safe default (deny) and log it.
#
# Usage:
#   board_gateway.sh                      # process board inbox (live Telegram)
#   board_gateway.sh --dry-run            # print cards only; no Telegram send
#   board_gateway.sh --reply "approve <id>"  # process a single reply string
#   board_gateway.sh --timeout-check      # sweep for aged-out requests only
#
# Reply input in dry-run: reads from stdin if --reply not given.
# Verdict messages are always written to disk regardless of dry-run mode.
#
# Logs: system/logs/bus.log (structured, same format as bus.py / consult_router.py)
# Timeout default: 48 hours (safe direction = deny / no action)
# No cron install. Vera triggers this each pass via the board inbox rule (WP7).

set -euo pipefail
export TZ=America/Edmonton

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
BUS_DIR="$OS_ROOT/system/bus"
BOARD_INBOX="$BUS_DIR/board/inbox"
BOARD_PROCESSED="$BUS_DIR/board/processed"
VERDICTS_DIR="$BUS_DIR/board/verdicts"
LOG_FILE="$OS_ROOT/system/logs/bus.log"
SCRIPTS_DIR="$OS_ROOT/system/scripts"
SEND_TELEGRAM="$SCRIPTS_DIR/send_telegram.sh"
PYTHON="${PYTHON:-python3}"

# Timeout in seconds (48 hours default safe timeout)
TIMEOUT_SECS="${BOARD_TIMEOUT_SECS:-172800}"

# Verify Python interpreter is available
command -v "$PYTHON" >/dev/null 2>&1 || { echo "ERROR: python interpreter not found: $PYTHON" >&2; exit 1; }

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_log() {
  local action="$1" outcome="$2" detail="${3:-}"
  local ts
  ts=$(date +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/')
  local line="${ts}	agent=board_gateway	action=${action}	outcome=${outcome}"
  [[ -n "$detail" ]] && line="${line}	detail=${detail}"
  mkdir -p "$(dirname "$LOG_FILE")"
  echo "$line" >> "$LOG_FILE"
}

_now_iso() {
  # ISO-8601 with Edmonton offset, e.g. 2026-07-07T14:30:00-06:00
  date +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/'
}

_now_epoch() {
  date +%s
}

_ts_to_epoch() {
  # Parse ISO-8601 timestamp to epoch seconds.
  # Returns -1 (sentinel) on parse failure so callers can distinguish
  # a bad timestamp from a real aged-out request.
  local result
  result=$(date -d "$1" +%s 2>/dev/null) && echo "$result" || echo "-1"
}

_find_by_id() {
  # Locate a message file in a directory whose "id" field matches req_id.
  # Filenames normally end in "-<id>.json" (fast glob path), but a producer
  # can write a request whose filename doesn't carry its id (has happened —
  # see reference_bus_reply_loop memory). When that happens the glob finds
  # nothing and the request gets stuck in the inbox forever, resending on
  # every pass. Fall back to scanning file contents by id so a filename
  # mismatch can't jam the queue.
  local dir="$1" req_id="$2" f
  [[ -d "$dir" ]] || return 1
  for f in "$dir"/*-"${req_id}".json; do
    [[ -f "$f" ]] && { echo "$f"; return 0; }
  done
  for f in "$dir"/*.json; do
    [[ -f "$f" ]] || continue
    [[ "$(_msg_field "$f" "id")" == "$req_id" ]] && { echo "$f"; return 0; }
  done
  return 1
}

_msg_field() {
  # Extract a field from a JSON message file using Python (no jq dependency).
  # Passes file and field via environment variables — never interpolated into
  # Python source — so filenames or values with quotes cannot break the syntax.
  local file="$1" field="$2"
  MSG_FILE="$file" MSG_FIELD="$field" "$PYTHON" -c '
import json, os, sys
try:
    d = json.load(open(os.environ["MSG_FILE"]))
    print(d.get(os.environ["MSG_FIELD"], ""))
except Exception as e:
    print(f"[board_gateway] _msg_field failed: {e}", file=sys.stderr)
    sys.exit(1)
' 2>/dev/null || { echo "[board_gateway] WARN: _msg_field extraction failed for field=$field file=$file" >&2; echo ""; }
}

# ---------------------------------------------------------------------------
# Verdict writer
# ---------------------------------------------------------------------------

_write_verdict() {
  local req_id="$1" decision="$2" from_agent="${3:-board}" note="${4:-}"
  local verdict_id="${req_id}-verdict"
  local ts
  ts=$(_now_iso)
  # ts-safe for filename: same logic as bus.py
  local ts_safe
  ts_safe=$(echo "$ts" | tr -d ':' | sed 's/+/p/g' | sed 's/-//g' | sed 's/T/T/')

  # Determine requester from board inbox (already moved to processed, or check verdicts_dir)
  local requester="unknown"
  local req_file
  req_file=$(_find_by_id "$BOARD_PROCESSED" "$req_id") || req_file=$(_find_by_id "$BOARD_INBOX" "$req_id") || true
  [[ -n "${req_file:-}" ]] && requester=$(_msg_field "$req_file" "from")

  # Build verdict JSON via Python json.dumps so that any special characters
  # (quotes, newlines, backslashes) in requester, note, or req_id cannot produce
  # invalid JSON. All variable data is passed as env vars — never interpolated
  # into Python source.
  local verdict_json
  verdict_json=$(
    REQ_ID="$req_id" DECISION="$decision" REQUESTER="$requester" NOTE="$note" \
    TS="$ts" VERDICT_ID="$verdict_id" \
    "$PYTHON" -c '
import json, os
e = os.environ
note = e["NOTE"]
decision = e["DECISION"]
req_id = e["REQ_ID"]
body = "Decision: " + decision + "\nRequest ID: " + req_id
if note:
    body += "\nNote: " + note
print(json.dumps({
    "id": e["VERDICT_ID"],
    "from": "board",
    "to": e["REQUESTER"],
    "subject": "Board verdict: " + decision + " " + chr(8212) + " " + req_id,
    "body": body,
    "thread": req_id,
    "type": "verdict",
    "ts": e["TS"]
}, indent=2))
'
  )

  # Deliver to requester's inbox
  if [[ "$requester" != "unknown" && "$requester" != "" ]]; then
    local dest_dir="$BUS_DIR/$requester/inbox"
    mkdir -p "$dest_dir"
    local dest="${dest_dir}/${ts_safe}-${verdict_id}.json"
    local tmp
    tmp=$(mktemp "${dest_dir}/.tmp-XXXXXX")
    echo "$verdict_json" > "$tmp"
    mv "$tmp" "$dest"
    _log "verdict_written" "ok" "id=${verdict_id} req_id=${req_id} decision=${decision} recipient=${requester}"
    echo "VERDICT: ${decision} → ${requester} inbox (${dest})"
    _notify_verdict "$req_id" "$decision" "$requester"
  else
    # Write to verdicts dir as fallback when requester is unknown
    mkdir -p "$VERDICTS_DIR"
    local dest="${VERDICTS_DIR}/${ts_safe}-${verdict_id}.json"
    local tmp
    tmp=$(mktemp "${VERDICTS_DIR}/.tmp-XXXXXX")
    echo "$verdict_json" > "$tmp"
    mv "$tmp" "$dest"
    _log "verdict_written" "warn" "id=${verdict_id} requester=unknown dest=${dest}"
    echo "VERDICT (no known requester): written to ${dest}"
    _notify_verdict "$req_id" "$decision" "unknown"
  fi
}

# ---------------------------------------------------------------------------
# Verdict notifier — confirms to Colton's Telegram that a verdict was recorded.
# _write_verdict runs on every path (reply, timeout sweep), so this is the
# single place a confirmation can be sent regardless of how the verdict happened.
# ---------------------------------------------------------------------------

_notify_verdict() {
  local req_id="$1" decision="$2" requester="$3"
  if [[ -x "$SEND_TELEGRAM" ]]; then
    if "$SEND_TELEGRAM" "BOARD VERDICT RECORDED
ID: ${req_id}
Decision: ${decision}
Notified: ${requester}"; then
      _log "verdict_notified" "ok" "req_id=${req_id} decision=${decision}"
    else
      _log "verdict_notified" "error" "req_id=${req_id} send_telegram_failed"
    fi
  else
    _log "verdict_notified" "error" "send_telegram_not_found=${SEND_TELEGRAM}"
  fi
}

# ---------------------------------------------------------------------------
# Card formatter
# ---------------------------------------------------------------------------

_format_card() {
  local req_file="$1"
  local req_id subject body requester ts
  req_id=$(_msg_field "$req_file" "id")
  subject=$(_msg_field "$req_file" "subject")
  body=$(_msg_field "$req_file" "body")
  requester=$(_msg_field "$req_file" "from")
  ts=$(_msg_field "$req_file" "ts")

  # Scan body for CFO/Legal signals (best-effort — look for keywords in body)
  local cfo_stance="" legal_stance=""
  if echo "$body" | grep -qi "cfo\|finance\|budget\|cost\|revenue"; then
    cfo_stance=" CFO: pending review."
  fi
  if echo "$body" | grep -qi "legal\|compliance\|external\|publish\|platform"; then
    legal_stance=" Legal: review required."
  fi

  cat <<CARD
--- BOARD REQUEST ---
ID:        ${req_id}
From:      ${requester}
Subject:   ${subject}
Received:  ${ts}
Summary:   ${body:0:200}
${cfo_stance}${legal_stance}
Timeout:   ${TIMEOUT_SECS}s (safe default: DENY)
Reply:     approve ${req_id} | no ${req_id}
---------------------
CARD
}

# ---------------------------------------------------------------------------
# Process a single reply string
# ---------------------------------------------------------------------------

_process_reply() {
  local reply="$1"
  local decision="" req_id=""

  if echo "$reply" | grep -qi "^approve "; then
    decision="approved"
    req_id=$(echo "$reply" | awk '{print $2}')
  elif echo "$reply" | grep -qi "^no "; then
    decision="denied"
    req_id=$(echo "$reply" | awk '{print $2}')
  else
    _log "reply_parse" "warn" "unrecognized_reply=$(echo "$reply" | head -c 80)"
    echo "WARN: unrecognized reply format. Expected: 'approve <id>' or 'no <id>'"
    return 1
  fi

  if [[ -z "$req_id" ]]; then
    _log "reply_parse" "error" "missing_req_id in reply"
    echo "ERROR: could not parse request ID from reply"
    return 1
  fi

  _log "reply_received" "ok" "decision=${decision} req_id=${req_id}"
  _write_verdict "$req_id" "$decision" "board"

  # Move original request to processed
  local req_file
  if req_file=$(_find_by_id "$BOARD_INBOX" "$req_id"); then
    mkdir -p "$BOARD_PROCESSED"
    mv "$req_file" "$BOARD_PROCESSED/"
    _log "request_processed" "ok" "req_id=${req_id} file=$(basename "$req_file")"
  else
    _log "request_processed" "warn" "req_id=${req_id} reason=no_matching_inbox_file"
  fi
  return 0
}

# ---------------------------------------------------------------------------
# Sweep aged-out requests
# ---------------------------------------------------------------------------

_timeout_check() {
  local now_epoch
  now_epoch=$(_now_epoch)
  local count=0

  [[ -d "$BOARD_INBOX" ]] || return 0

  for req_file in "$BOARD_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    local ts req_id type
    ts=$(_msg_field "$req_file" "ts")
    req_id=$(_msg_field "$req_file" "id")
    type=$(_msg_field "$req_file" "type")

    # Only "request" messages need an approve/deny verdict. Other types
    # (memo, verdict, task_proposal, ...) sitting in the board inbox are not
    # pending approvals — sweeping them through the deny path manufactures a
    # verdict nobody asked for and mails it back to the sender, which can
    # trigger another acknowledgement memo and loop indefinitely (each cycle
    # appending another "-verdict-<ts>" to the id). Archive them silently
    # once stale instead.
    if [[ "$type" != "request" ]]; then
      local req_epoch_nonreq
      req_epoch_nonreq=$(_ts_to_epoch "$ts")
      if [[ $req_epoch_nonreq -ne -1 && $(( now_epoch - req_epoch_nonreq )) -gt $TIMEOUT_SECS ]]; then
        _log "timeout_sweep" "archived_stale_non_request" "req_id=${req_id} type=${type}"
        mkdir -p "$BOARD_PROCESSED"
        mv "$req_file" "$BOARD_PROCESSED/"
      fi
      continue
    fi

    local req_epoch
    req_epoch=$(_ts_to_epoch "$ts")

    # -1 sentinel means _ts_to_epoch could not parse the timestamp.
    # Treat as a distinct failure — log bad_timestamp, not aged_out, so
    # operators can distinguish clock-skew/timeout from malformed data.
    if [[ $req_epoch -eq -1 ]]; then
      _log "timeout_sweep" "bad_timestamp" "req_id=${req_id} ts=${ts} safe_default=deny"
      echo "BAD TIMESTAMP: request ${req_id} has unparseable ts='${ts}' — applying safe default: DENY"
      _write_verdict "$req_id" "denied" "board" "Unparseable timestamp '${ts}' — safe default applied"
      mkdir -p "$BOARD_PROCESSED"
      mv "$req_file" "$BOARD_PROCESSED/"
      _log "request_processed" "ok" "req_id=${req_id} reason=bad_timestamp"
      count=$(( count + 1 ))
      continue
    fi

    local age=$(( now_epoch - req_epoch ))

    if [[ $age -gt $TIMEOUT_SECS ]]; then
      _log "timeout_sweep" "aged_out" "req_id=${req_id} age_secs=${age} safe_default=deny"
      echo "TIMEOUT: request ${req_id} aged out (${age}s > ${TIMEOUT_SECS}s) — applying safe default: DENY"
      _write_verdict "$req_id" "denied" "board" "Request timed out after ${age}s — safe default applied"
      mkdir -p "$BOARD_PROCESSED"
      mv "$req_file" "$BOARD_PROCESSED/"
      _log "request_processed" "ok" "req_id=${req_id} reason=timeout"
      count=$(( count + 1 ))
    fi
  done

  if [[ $count -gt 0 ]]; then
    _log "timeout_sweep" "ok" "aged_out_count=${count}"
    echo "TIMEOUT SWEEP: applied safe default to ${count} aged-out request(s)"
  fi
}

# ---------------------------------------------------------------------------
# Main processing loop
# ---------------------------------------------------------------------------

_process_inbox() {
  local dry_run="${1:-false}"
  mkdir -p "$BOARD_INBOX" "$BOARD_PROCESSED" "$VERDICTS_DIR"

  local found=0
  for req_file in "$BOARD_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    found=$(( found + 1 ))
    local req_id subject type
    req_id=$(_msg_field "$req_file" "id")
    subject=$(_msg_field "$req_file" "subject")
    type=$(_msg_field "$req_file" "type")

    # Only process 'request' type messages
    if [[ "$type" != "request" ]]; then
      _log "process_inbox" "skip" "req_id=${req_id} type=${type} reason=not_a_request"
      continue
    fi

    local card
    card=$(_format_card "$req_file")

    if [[ "$dry_run" == "true" ]]; then
      echo "DRY-RUN — board card for ${req_id}:"
      echo "$card"
      _log "card_generated" "dry_run" "req_id=${req_id}"
    else
      # Send via existing send_telegram.sh
      if [[ -x "$SEND_TELEGRAM" ]]; then
        if "$SEND_TELEGRAM" "$card"; then
          _log "card_sent" "ok" "req_id=${req_id}"
          echo "CARD SENT: ${req_id} → Telegram"
        else
          _log "card_sent" "error" "req_id=${req_id} send_telegram_failed"
          echo "ERROR: Telegram send failed for ${req_id}" >&2
        fi
      else
        _log "card_sent" "error" "send_telegram_not_found=${SEND_TELEGRAM}"
        echo "ERROR: send_telegram.sh not found at ${SEND_TELEGRAM}" >&2
      fi
    fi
  done

  if [[ $found -eq 0 ]]; then
    _log "process_inbox" "ok" "no_pending_requests"
  fi
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

DRY_RUN=false
REPLY_STR=""
TIMEOUT_ONLY=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)   DRY_RUN=true ;;
    --reply)     shift; REPLY_STR="${1:-}" ;;
    --timeout-check) TIMEOUT_ONLY=true ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

# Always run timeout check first
_timeout_check

if [[ "$TIMEOUT_ONLY" == "true" ]]; then
  exit 0
fi

# If a reply string was provided, process it
if [[ -n "$REPLY_STR" ]]; then
  _process_reply "$REPLY_STR"
  exit $?
fi

# If dry-run without explicit reply, process inbox (dry) and optionally read stdin
_process_inbox "$DRY_RUN"

# In dry-run mode, also accept a reply from stdin for testing
if [[ "$DRY_RUN" == "true" && ! -t 0 ]]; then
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    echo "PROCESSING REPLY (dry-run stdin): $line"
    _process_reply "$line"
  done
fi
