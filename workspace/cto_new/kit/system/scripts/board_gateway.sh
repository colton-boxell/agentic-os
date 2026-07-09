#!/usr/bin/env bash
# board_gateway.sh — Board approval gateway for the Agentic OS file bus.
#
# Mirrors unhandled system/bus/board/inbox/ request messages to Telegram
# as short approval cards. Parses reply files for "approve <id>" / "no <id>"
# and writes a verdict message threaded to the request.
#
# Usage:
#   board_gateway.sh                      # process board inbox (live Telegram)
#   board_gateway.sh --dry-run            # print cards only; no Telegram send
#   board_gateway.sh --reply "approve <id>"
#   board_gateway.sh --timeout-check
#
# Requires: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID in env or $OS_ROOT/.env
# Timeout default: 48 hours (safe direction = deny)

set -euo pipefail
export TZ="${VERA_TZ:-America/Edmonton}"

OS_ROOT="${OS_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"
BUS_DIR="$OS_ROOT/system/bus"
BOARD_INBOX="$BUS_DIR/board/inbox"
BOARD_PROCESSED="$BUS_DIR/board/processed"
VERDICTS_DIR="$BUS_DIR/board/verdicts"
LOG_FILE="$OS_ROOT/system/logs/bus.log"
SCRIPTS_DIR="$OS_ROOT/system/scripts"
SEND_TELEGRAM="$SCRIPTS_DIR/send_telegram.sh"
TIMEOUT_SECS="${BOARD_TIMEOUT_SECS:-172800}"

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
  date +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/'
}

_now_epoch() { date +%s; }
_ts_to_epoch() { date -d "$1" +%s 2>/dev/null || echo 0; }

_msg_field() {
  python3 -c "import json,sys; d=json.load(open('$1')); print(d.get('$2',''))" 2>/dev/null || echo ""
}

_write_verdict() {
  local req_id="$1" decision="$2" from_agent="${3:-board}" note="${4:-}"
  local verdict_id="${req_id}-verdict"
  local ts; ts=$(_now_iso)
  local ts_safe; ts_safe=$(echo "$ts" | tr -d ':' | sed 's/+/p/g' | sed 's/-//g' | sed 's/T/T/')
  local requester="unknown" req_file

  if [[ -d "$BOARD_PROCESSED" ]]; then
    for req_file in "$BOARD_PROCESSED"/*-"${req_id}".json; do
      [[ -f "$req_file" ]] && requester=$(_msg_field "$req_file" "from") && break
    done
  fi
  if [[ "$requester" == "unknown" && -d "$BOARD_INBOX" ]]; then
    for req_file in "$BOARD_INBOX"/*-"${req_id}".json; do
      [[ -f "$req_file" ]] && requester=$(_msg_field "$req_file" "from") && break
    done
  fi

  local verdict_json
  verdict_json=$(cat <<JSONEOF
{
  "id": "${verdict_id}",
  "from": "board",
  "to": "${requester}",
  "subject": "Board verdict: ${decision} — ${req_id}",
  "body": "Decision: ${decision}\nRequest ID: ${req_id}${note:+\nNote: $note}",
  "thread": "${req_id}",
  "type": "verdict",
  "ts": "${ts}"
}
JSONEOF
  )

  if [[ "$requester" != "unknown" && "$requester" != "" ]]; then
    local dest_dir="$BUS_DIR/$requester/inbox"
    mkdir -p "$dest_dir"
    local dest="${dest_dir}/${ts_safe}-${verdict_id}.json"
    local tmp; tmp=$(mktemp "${dest_dir}/.tmp-XXXXXX")
    echo "$verdict_json" > "$tmp"
    mv "$tmp" "$dest"
    _log "verdict_written" "ok" "id=${verdict_id} decision=${decision} recipient=${requester}"
  else
    mkdir -p "$VERDICTS_DIR"
    local dest="${VERDICTS_DIR}/${ts_safe}-${verdict_id}.json"
    local tmp; tmp=$(mktemp "${VERDICTS_DIR}/.tmp-XXXXXX")
    echo "$verdict_json" > "$tmp"
    mv "$tmp" "$dest"
    _log "verdict_written" "warn" "id=${verdict_id} requester=unknown"
  fi
}

_format_card() {
  local req_file="$1"
  local req_id subject body requester ts
  req_id=$(_msg_field "$req_file" "id")
  subject=$(_msg_field "$req_file" "subject")
  body=$(_msg_field "$req_file" "body")
  requester=$(_msg_field "$req_file" "from")
  ts=$(_msg_field "$req_file" "ts")
  cat <<CARD
--- BOARD REQUEST ---
ID:        ${req_id}
From:      ${requester}
Subject:   ${subject}
Received:  ${ts}
Summary:   ${body:0:200}
Timeout:   ${TIMEOUT_SECS}s (safe default: DENY)
Reply:     approve ${req_id} | no ${req_id}
---------------------
CARD
}

_process_reply() {
  local reply="$1" decision="" req_id=""
  if echo "$reply" | grep -qi "^approve "; then
    decision="approved"; req_id=$(echo "$reply" | awk '{print $2}')
  elif echo "$reply" | grep -qi "^no "; then
    decision="denied"; req_id=$(echo "$reply" | awk '{print $2}')
  else
    echo "WARN: unrecognized reply format. Expected: 'approve <id>' or 'no <id>'"
    return 1
  fi
  [[ -z "$req_id" ]] && { echo "ERROR: could not parse request ID"; return 1; }
  _log "reply_received" "ok" "decision=${decision} req_id=${req_id}"
  _write_verdict "$req_id" "$decision" "board"
  if [[ -d "$BOARD_INBOX" ]]; then
    for req_file in "$BOARD_INBOX"/*-"${req_id}".json; do
      if [[ -f "$req_file" ]]; then
        mkdir -p "$BOARD_PROCESSED"
        mv "$req_file" "$BOARD_PROCESSED/"
      fi
    done
  fi
}

_timeout_check() {
  local now_epoch; now_epoch=$(_now_epoch)
  [[ -d "$BOARD_INBOX" ]] || return 0
  for req_file in "$BOARD_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    local ts req_id req_epoch age
    ts=$(_msg_field "$req_file" "ts")
    req_id=$(_msg_field "$req_file" "id")
    req_epoch=$(_ts_to_epoch "$ts")
    age=$(( now_epoch - req_epoch ))
    if [[ $age -gt $TIMEOUT_SECS ]]; then
      _write_verdict "$req_id" "denied" "board" "Request timed out after ${age}s — safe default applied"
      mkdir -p "$BOARD_PROCESSED"
      mv "$req_file" "$BOARD_PROCESSED/"
      _log "timeout_sweep" "ok" "req_id=${req_id} age_secs=${age}"
    fi
  done
}

_process_inbox() {
  local dry_run="${1:-false}"
  mkdir -p "$BOARD_INBOX" "$BOARD_PROCESSED" "$VERDICTS_DIR"
  local found=0
  for req_file in "$BOARD_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    found=$(( found + 1 ))
    local type; type=$(_msg_field "$req_file" "type")
    [[ "$type" != "request" ]] && continue
    local card; card=$(_format_card "$req_file")
    local req_id; req_id=$(_msg_field "$req_file" "id")
    if [[ "$dry_run" == "true" ]]; then
      echo "DRY-RUN — board card for ${req_id}:"; echo "$card"
    else
      if [[ -x "$SEND_TELEGRAM" ]]; then
        "$SEND_TELEGRAM" "$card" && _log "card_sent" "ok" "req_id=${req_id}" \
          || _log "card_sent" "error" "req_id=${req_id}"
      else
        echo "ERROR: send_telegram.sh not found at ${SEND_TELEGRAM}" >&2
        _log "card_sent" "error" "send_telegram_not_found"
      fi
    fi
  done
  [[ $found -eq 0 ]] && _log "process_inbox" "ok" "no_pending_requests"
}

DRY_RUN=false REPLY_STR="" TIMEOUT_ONLY=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)         DRY_RUN=true ;;
    --reply)           shift; REPLY_STR="${1:-}" ;;
    --timeout-check)   TIMEOUT_ONLY=true ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

_timeout_check
[[ "$TIMEOUT_ONLY" == "true" ]] && exit 0
[[ -n "$REPLY_STR" ]] && { _process_reply "$REPLY_STR"; exit $?; }
_process_inbox "$DRY_RUN"
if [[ "$DRY_RUN" == "true" && ! -t 0 ]]; then
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    _process_reply "$line"
  done
fi
