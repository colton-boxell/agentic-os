#!/bin/bash
set -euo pipefail
# Theo — contracting.dispatcher. Qualify signals -> leads, render + send approval digest.
# Policy: digest goes to Colton's Telegram ONLY (amendment in Task 12). DRY_RUN=1 -> no send.

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
DATA="${OS_ROOT}/data/contracting"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "${DATA}/job_leads" "${DATA}/outreach/pending" "$(dirname "$LOG_FILE")"
with_lock contracting.dispatcher

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.dispatcher] $2" | tee -a "$LOG_FILE"; }

_log INFO "dispatch started dry_run=${DRY_RUN:-0}"

RESULT=$(python3 "${CTR}/scripts/qualify.py" --config "${CTR}/config.yaml" \
  --signals-dir "${DATA}/signals" --leads-dir "${DATA}/job_leads") \
  || { _log ERROR "qualify failed"; exit 1; }
_log INFO "$RESULT"

DIGEST_PATH=$(python3 "${CTR}/scripts/digest.py" --leads-dir "${DATA}/job_leads" \
  --pending-dir "${DATA}/outreach/pending" --signals-dir "${DATA}/signals" \
  --out-dir "${DATA}/outreach") \
  || { _log ERROR "digest render failed"; exit 1; }

if [[ "$DIGEST_PATH" == "EMPTY" ]]; then
  _log INFO "nothing to approve today"; exit 0
fi

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  _log INFO "dry run: digest at $DIGEST_PATH (not sent)"
elif telegram_send "$(cat "$DIGEST_PATH")"; then
  _log INFO "digest sent to Telegram"
else
  REQ_ID="ctr-digest-$(date +%s)"
  # board_gateway.sh's verdict writer resolves the requester by globbing
  # inbox/processed for a filename ending in "-${req_id}.json" — the filename
  # must carry the same id as the message body, or verdicts route to "unknown".
  FALLBACK="${OS_ROOT}/system/bus/board/inbox/$(date +%Y%m%dT%H%M%S)-${REQ_ID}.json"
  python3 - "$DIGEST_PATH" "$FALLBACK" "$REQ_ID" <<'PYEOF'
import json, sys, datetime, pathlib
p, out, req_id = sys.argv[1], sys.argv[2], sys.argv[3]
msg = {"id": req_id, "from": "contracting.dispatcher",
       "to": "board", "subject": "Contracting approval digest (Telegram send FAILED)",
       "body": pathlib.Path(p).read_text(), "thread": None, "type": "request",
       "ts": datetime.datetime.now().astimezone().isoformat()}
pathlib.Path(out).write_text(json.dumps(msg, indent=2))
PYEOF
  _log ERROR "telegram send FAILED — digest routed to board inbox: $FALLBACK"
fi
_log INFO "dispatch complete"
