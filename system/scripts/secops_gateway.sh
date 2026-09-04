#!/usr/bin/env bash
# secops_gateway.sh — SecOps Gate orchestration.
#
# Processes system/bus/secops/inbox/ for type=request messages with an action block.
# Runs secops_review.py for each, then:
#   approved  → verdict message + token file to requester; Telegram notify line
#   escalate  → forward to board/inbox with [secops: escalated] prefix
#   denied    → verdict message with reasons to requester
#
# Timeout: requests older than 6h without a decision are denied (safe default).
#
# Usage:
#   secops_gateway.sh                  # process inbox (live)
#   secops_gateway.sh --dry-run        # print decisions; no Telegram; no token write
#   secops_gateway.sh --timeout-check  # sweep aged-out requests only
#
# Logs: system/logs/secops.log
# Respects: SECOPS_SHADOW=1 — gateway runs but Ren blocks execution of approved tokens

set -euo pipefail
export TZ=America/Edmonton

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
BUS_DIR="$OS_ROOT/system/bus"
SECOPS_INBOX="$BUS_DIR/secops/inbox"
SECOPS_PROCESSED="$BUS_DIR/secops/processed"
SECOPS_VERDICTS="$BUS_DIR/secops/verdicts"
BOARD_INBOX="$BUS_DIR/board/inbox"
LOG_FILE="$OS_ROOT/system/logs/secops.log"
SCRIPTS_DIR="$OS_ROOT/system/scripts"
SEND_TELEGRAM="$SCRIPTS_DIR/send_telegram.sh"
REVIEW_PY="$SCRIPTS_DIR/secops_review.py"
PYTHON="${PYTHON:-python3}"

TIMEOUT_SECS="${SECOPS_TIMEOUT_SECS:-21600}"   # 6 hours

# Single-instance guard
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"
with_lock secops_gateway

_log() {
  local action="$1" outcome="$2" detail="${3:-}"
  local ts
  ts=$(date +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/')
  local line="${ts}	agent=secops_gateway	action=${action}	outcome=${outcome}"
  [[ -n "$detail" ]] && line="${line}	detail=${detail}"
  mkdir -p "$(dirname "$LOG_FILE")"
  echo "$line" >> "$LOG_FILE"
}

_now_iso() {
  date +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/'
}

_now_epoch() { date +%s; }

_ts_to_epoch() {
  date -d "$1" +%s 2>/dev/null || echo "-1"
}

_msg_field() {
  local file="$1" field="$2"
  MSG_FILE="$file" MSG_FIELD="$field" "$PYTHON" -c '
import json, os, sys
try:
    d = json.load(open(os.environ["MSG_FILE"]))
    print(d.get(os.environ["MSG_FIELD"], ""))
except Exception as e:
    print(f"[secops_gateway] _msg_field failed: {e}", file=sys.stderr)
    sys.exit(1)
' 2>/dev/null || echo ""
}

_ts_safe() {
  echo "$1" | tr -d ':' | sed 's/+/p/g' | sed 's/-//g' | sed 's/T/T/'
}

# ---------------------------------------------------------------------------
# Write verdict message to requester's inbox
# ---------------------------------------------------------------------------

_write_verdict_msg() {
  local req_id="$1" decision="$2" requester="$3" reason_body="${4:-}"
  local verdict_id="${req_id}-secops-verdict"
  local ts
  ts=$(_now_iso)
  local ts_safe
  ts_safe=$(_ts_safe "$ts")

  local body="Decision: ${decision}\nRequest ID: ${req_id}"
  [[ -n "$reason_body" ]] && body="${body}\n${reason_body}"

  local verdict_json
  verdict_json=$(
    REQ_ID="$req_id" DECISION="$decision" REQUESTER="$requester" BODY="$body" \
    TS="$ts" VERDICT_ID="$verdict_id" \
    "$PYTHON" -c '
import json, os
e = os.environ
print(json.dumps({
    "id": e["VERDICT_ID"],
    "from": "secops.lead",
    "to": e["REQUESTER"],
    "subject": "SecOps verdict: " + e["DECISION"] + " — " + e["REQ_ID"],
    "body": e["BODY"].replace("\\n", "\n"),
    "thread": e["REQ_ID"],
    "type": "verdict",
    "ts": e["TS"]
}, indent=2))
'
  )

  local dest_dir="$BUS_DIR/$requester/inbox"
  mkdir -p "$dest_dir"
  local dest="${dest_dir}/${ts_safe}-${verdict_id}.json"
  local tmp
  tmp=$(mktemp "${dest_dir}/.tmp-XXXXXX")
  echo "$verdict_json" > "$tmp"
  mv "$tmp" "$dest"
  _log "verdict_written" "ok" "req_id=${req_id} decision=${decision} recipient=${requester}"
}

# ---------------------------------------------------------------------------
# Write token file (single-use approval credential for Ren)
# ---------------------------------------------------------------------------

_write_token() {
  local req_id="$1" payload_digest="$2"
  local ts
  ts=$(_now_iso)
  # Expiry: 24 hours
  local expires_epoch=$(( $(_now_epoch) + 86400 ))
  local expires_ts
  expires_ts=$(date -d "@${expires_epoch}" +"%Y-%m-%dT%H:%M:%S%z" | sed 's/\([+-][0-9][0-9]\)\([0-9][0-9]\)$/\1:\2/')

  local token_file="$SECOPS_VERDICTS/${req_id}.token.json"
  local tmp
  tmp=$(mktemp "${SECOPS_VERDICTS}/.tmp-XXXXXX")
  REQ_ID="$req_id" DIGEST="$payload_digest" ISSUED="$ts" EXPIRES="$expires_ts" \
  "$PYTHON" -c '
import json, os
e = os.environ
print(json.dumps({
    "req_id": e["REQ_ID"],
    "decision": "approved",
    "payload_digest": e["DIGEST"],
    "issued_ts": e["ISSUED"],
    "expires_ts": e["EXPIRES"],
    "consumed": False
}, indent=2))
' > "$tmp"
  mv "$tmp" "$token_file"
  _log "token_written" "ok" "req_id=${req_id} token=${token_file}"
  echo "$token_file"
}

# ---------------------------------------------------------------------------
# Forward to board
# ---------------------------------------------------------------------------

_escalate_to_board() {
  local req_file="$1" req_id="$2" reason="${3:-secops escalation}"
  local ts
  ts=$(_now_iso)
  local ts_safe
  ts_safe=$(_ts_safe "$ts")

  # Patch subject + body in the forwarded message
  local orig_subject orig_body orig_from
  orig_subject=$(_msg_field "$req_file" "subject")
  orig_body=$(_msg_field "$req_file" "body")
  orig_from=$(_msg_field "$req_file" "from")

  local fwd_json
  fwd_json=$(
    REQ_ID="$req_id" ORIG_FROM="$orig_from" ORIG_SUBJECT="$orig_subject" \
    ORIG_BODY="$orig_body" REASON="$reason" TS="$ts" \
    "$PYTHON" -c '
import json, os
e = os.environ
print(json.dumps({
    "id": e["REQ_ID"] + "-board-fwd",
    "from": e["ORIG_FROM"],
    "to": "board",
    "subject": "[secops: escalated] " + e["ORIG_SUBJECT"][:120],
    "body": "[SecOps escalation reason: " + e["REASON"] + "]\n\n" + e["ORIG_BODY"],
    "thread": e["REQ_ID"],
    "type": "request",
    "ts": e["TS"]
}, indent=2))
'
  )

  mkdir -p "$BOARD_INBOX"
  local dest="${BOARD_INBOX}/${ts_safe}-${req_id}-board-fwd.json"
  local tmp
  tmp=$(mktemp "${BOARD_INBOX}/.tmp-XXXXXX")
  echo "$fwd_json" > "$tmp"
  mv "$tmp" "$dest"
  _log "escalated_to_board" "ok" "req_id=${req_id} reason=${reason}"
  echo "ESCALATED: ${req_id} → board/inbox"
}

# ---------------------------------------------------------------------------
# Timeout sweep
# ---------------------------------------------------------------------------

_timeout_check() {
  local now_epoch
  now_epoch=$(_now_epoch)
  local count=0

  [[ -d "$SECOPS_INBOX" ]] || return 0

  for req_file in "$SECOPS_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    local ts req_id requester
    ts=$(_msg_field "$req_file" "ts")
    req_id=$(_msg_field "$req_file" "id")
    requester=$(_msg_field "$req_file" "from")
    local req_epoch
    req_epoch=$(_ts_to_epoch "$ts")

    if [[ $req_epoch -eq -1 ]]; then
      _log "timeout_sweep" "bad_timestamp" "req_id=${req_id}"
      _write_verdict_msg "$req_id" "denied" "$requester" "Unparseable timestamp — safe default applied"
      mkdir -p "$SECOPS_PROCESSED"
      mv "$req_file" "$SECOPS_PROCESSED/"
      count=$(( count + 1 ))
      continue
    fi

    local age=$(( now_epoch - req_epoch ))
    if [[ $age -gt $TIMEOUT_SECS ]]; then
      _log "timeout_sweep" "aged_out" "req_id=${req_id} age_secs=${age}"
      _write_verdict_msg "$req_id" "denied" "$requester" "Request aged out after ${age}s (>${TIMEOUT_SECS}s) — safe default: deny"
      mkdir -p "$SECOPS_PROCESSED"
      mv "$req_file" "$SECOPS_PROCESSED/"
      echo "TIMEOUT: ${req_id} denied after ${age}s"
      count=$(( count + 1 ))
    fi
  done

  [[ $count -gt 0 ]] && _log "timeout_sweep" "ok" "count=${count}"
  return 0
}

# ---------------------------------------------------------------------------
# Process a single request
# ---------------------------------------------------------------------------

_process_request() {
  local req_file="$1" dry_run="${2:-false}"
  local req_id requester payload_digest
  req_id=$(_msg_field "$req_file" "id")
  requester=$(_msg_field "$req_file" "from")

  _log "processing" "start" "req_id=${req_id} from=${requester}"

  # Run the review engine — write output to temp file to avoid shell quoting issues
  local review_tmp
  review_tmp=$(mktemp /tmp/secops-review-XXXXXX.json)
  "$PYTHON" "$REVIEW_PY" "$req_file" > "$review_tmp" 2>/dev/null || true

  # Validate review output is parseable; if not, safe-default deny
  if ! "$PYTHON" -c "import json; json.load(open('$review_tmp'))" 2>/dev/null; then
    _log "review_engine" "error" "req_id=${req_id} unparseable_output"
    _write_verdict_msg "$req_id" "denied" "$requester" "Review engine error — safe default: deny"
    rm -f "$review_tmp"
    mkdir -p "$SECOPS_PROCESSED"
    mv "$req_file" "$SECOPS_PROCESSED/"
    return 0
  fi

  local decision tier
  decision=$("$PYTHON" -c "import json; d=json.load(open('$review_tmp')); print(d.get('decision','denied'))" 2>/dev/null || echo "denied")
  tier=$("$PYTHON" -c "import json; d=json.load(open('$review_tmp')); print(d.get('tier','B'))" 2>/dev/null || echo "B")

  # Extract payload_digest for token (from action block in original request)
  payload_digest=$("$PYTHON" -c "
import json, sys
try:
    msg = json.load(open(sys.argv[1]))
    print(msg.get('action', {}).get('payload_digest', ''))
except:
    print('')
" "$req_file" 2>/dev/null || echo "")

  # Extract escalation reason (first failed check or non-approve memo)
  local escalation_reason
  escalation_reason=$("$PYTHON" -c "
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    checks = d.get('checks', [])
    memos = d.get('memos', [])
    for c in checks:
        if c.get('result') == 'fail':
            print(c.get('detail', 'check failed')[:200])
            sys.exit(0)
    for m in memos:
        if m.get('verdict') in ('deny', 'escalate'):
            print(m.get('reason', 'reviewer escalated')[:200])
            sys.exit(0)
    print('no specific reason')
except:
    print('review engine error')
" "$review_tmp" 2>/dev/null || echo "review engine error")

  rm -f "$review_tmp"

  _log "review_result" "$decision" "req_id=${req_id} tier=${tier}"

  if [[ "$dry_run" == "true" ]]; then
    echo "DRY-RUN: ${req_id} → ${decision} (tier ${tier}) — ${escalation_reason}"
    # Still move to processed in dry-run to avoid reprocessing
    mkdir -p "$SECOPS_PROCESSED"
    mv "$req_file" "$SECOPS_PROCESSED/"
    return 0
  fi

  case "$decision" in
    approved)
      _write_verdict_msg "$req_id" "approved" "$requester" "Tier A — all checks passed."
      local token_file
      token_file=$(_write_token "$req_id" "$payload_digest")
      echo "APPROVED: ${req_id} → token at ${token_file}"
      # Batch Telegram notify (one line; caller aggregates)
      echo "✅ SecOps auto-approved: ${req_id} from ${requester}" >> /tmp/secops_telegram_batch.$$
      ;;
    denied)
      _write_verdict_msg "$req_id" "denied" "$requester" "Denied: ${escalation_reason}"
      echo "DENIED: ${req_id} — ${escalation_reason}"
      ;;
    escalate)
      _escalate_to_board "$req_file" "$req_id" "$escalation_reason"
      _write_verdict_msg "$req_id" "escalated" "$requester" "Escalated to Board: ${escalation_reason}"
      ;;
    *)
      _log "process_request" "error" "req_id=${req_id} unknown_decision=${decision}"
      _write_verdict_msg "$req_id" "denied" "$requester" "Internal error: unknown decision"
      ;;
  esac

  # CRM handoff: if the request names a deal_id, stamp cleared/lost on it.
  # No-op for requests that don't carry one (most don't yet).
  local deal_id
  deal_id=$("$PYTHON" -c "
import json, sys
try:
    msg = json.load(open(sys.argv[1]))
    print(msg.get('action', {}).get('deal_id', ''))
except Exception:
    print('')
" "$req_file" 2>/dev/null || echo "")
  if [[ -n "$deal_id" ]]; then
    if [[ "$decision" == "approved" ]]; then
      "$PYTHON" "$OS_ROOT/system/scripts/crm.py" advance "$deal_id" --stage cleared --agent secops.lead --ref "$req_id" \
        >> "$OS_ROOT/system/logs/secops.log" 2>&1 || _log "crm_advance" "error" "deal_id=${deal_id} req_id=${req_id}"
    elif [[ "$decision" == "denied" ]]; then
      "$PYTHON" "$OS_ROOT/system/scripts/crm.py" advance "$deal_id" --stage lost --agent secops.lead --ref "$req_id" \
        --notes "denied: ${escalation_reason}" \
        >> "$OS_ROOT/system/logs/secops.log" 2>&1 || _log "crm_advance" "error" "deal_id=${deal_id} req_id=${req_id}"
    fi
  fi

  mkdir -p "$SECOPS_PROCESSED"
  mv "$req_file" "$SECOPS_PROCESSED/"
}

# ---------------------------------------------------------------------------
# Send batched Telegram digest
# ---------------------------------------------------------------------------

_send_telegram_batch() {
  local batch_file="/tmp/secops_telegram_batch.$$"
  [[ -f "$batch_file" ]] || return 0
  local count
  count=$(wc -l < "$batch_file")
  [[ $count -eq 0 ]] && { rm -f "$batch_file"; return 0; }
  local msg
  msg="🔐 SecOps gate: ${count} action(s) auto-approved this pass:
$(cat "$batch_file")"
  if [[ -x "$SEND_TELEGRAM" ]]; then
    "$SEND_TELEGRAM" "$msg" && _log "telegram_digest" "ok" "count=${count}" || \
      _log "telegram_digest" "error" "send_failed"
  fi
  rm -f "$batch_file"
}

# ---------------------------------------------------------------------------
# Main inbox processing
# ---------------------------------------------------------------------------

_process_inbox() {
  local dry_run="${1:-false}"
  mkdir -p "$SECOPS_INBOX" "$SECOPS_PROCESSED" "$SECOPS_VERDICTS"

  local found=0
  for req_file in "$SECOPS_INBOX"/*.json; do
    [[ -f "$req_file" ]] || continue
    local type
    type=$(_msg_field "$req_file" "type")
    [[ "$type" != "request" ]] && continue
    found=$(( found + 1 ))
    _process_request "$req_file" "$dry_run"
  done

  [[ $found -eq 0 ]] && _log "process_inbox" "ok" "no_pending_requests"

  [[ "$dry_run" != "true" ]] && _send_telegram_batch
  return 0
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

DRY_RUN=false
TIMEOUT_ONLY=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)        DRY_RUN=true ;;
    --timeout-check)  TIMEOUT_ONLY=true ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

_log "gateway_start" "ok" "dry_run=${DRY_RUN} shadow=${SECOPS_SHADOW:-0}"

_timeout_check

if [[ "$TIMEOUT_ONLY" == "true" ]]; then
  exit 0
fi

_process_inbox "$DRY_RUN"
