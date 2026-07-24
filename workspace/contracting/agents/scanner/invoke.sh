#!/bin/bash
set -euo pipefail
# Nadia — contracting.scanner. Daily demand-signal scrape via Ren, per niche config.
# DRY_RUN=1 -> use tests fixture instead of Ren (deterministic; no network).

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
SIGNALS_DIR="${OS_ROOT}/data/contracting/signals"
BUS_DIR="${OS_ROOT}/system/bus"
INBOX="${BUS_DIR}/contracting.scanner/inbox"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "$SIGNALS_DIR" "$(dirname "$LOG_FILE")" "$INBOX"
with_lock contracting.scanner

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.scanner] $2" | tee -a "$LOG_FILE"; }

_await_reply() {
  # $1 = request id -> prints the reply body to stdout, empty if none arrived.
  local req_id="$1" reply_file="" body=""
  for i in {1..36}; do
    sleep 5
    reply_file=$(ls -1t "$INBOX"/re-"${req_id}"-*.json 2>/dev/null | head -1 || true)
    if [[ -n "$reply_file" ]]; then
      body=$(python3 -c "import sys, json; print(json.load(open(sys.argv[1])).get('body',''))" "$reply_file")
      mkdir -p "${BUS_DIR}/contracting.scanner/processed"
      mv "$reply_file" "${BUS_DIR}/contracting.scanner/processed/"
      break
    fi
  done
  printf '%s' "$body"
}

NICHE=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche'])")
_log INFO "scan started niche=$NICHE dry_run=${DRY_RUN:-0}"

# --- Source 1: Edmonton open-data building permits — independent, deterministic
# parse (no Hermes). Runs first and never blocks on the demand-signal path below:
# free, public, first-party, never rate-limited or stale the way a scraped forum
# post or a paywalled lead vendor can be.
if [[ "${DRY_RUN:-0}" == "1" ]]; then
  PERMIT_RAW=$(cat "${CTR}/scripts/tests/fixtures/permits_raw.json")
  PERMIT_URL="https://data.edmonton.ca/resource/24uj-dj8v.json?fixture=1"
else
  PERMIT_URL=$(python3 -c "
import yaml, sys
sys.path.insert(0, '${CTR}/scripts')
from permits import build_query_url
from datetime import datetime
cfg = yaml.safe_load(open('${CTR}/config.yaml'))['permit_source']
print(build_query_url(cfg, datetime.now().astimezone()))")
  PERMIT_REQ_ID="ctr-permits-$(date +%s)"
  PERMIT_REQ_FILE=$(mktemp -t ctr_permit_req.XXXXXX)
  python3 - "$PERMIT_REQ_ID" "$PERMIT_URL" <<'PYEOF' > "$PERMIT_REQ_FILE"
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.scanner",
  "to": "system.network_coordinator",
  "subject": "Edmonton open-data building permits",
  "body": "SCRAPE_URLS:\n" + sys.argv[2],
  "thread": None, "type": "request", "ts": datetime.datetime.now().astimezone().isoformat()}))
PYEOF
  if python3 "${SCRIPTS_DIR}/bus.py" send "$PERMIT_REQ_FILE"; then
    rm -f "$PERMIT_REQ_FILE"
    PERMIT_RAW=$(_await_reply "$PERMIT_REQ_ID")
  else
    _log WARN "permit fetch: Ren send failed"
    rm -f "$PERMIT_REQ_FILE"
    PERMIT_RAW=""
  fi
fi

if [[ -n "${PERMIT_RAW:-}" ]]; then
  PERMIT_COUNT=$(printf '%s' "$PERMIT_RAW" | python3 "${CTR}/scripts/permits.py" --niche "$NICHE" --source-url "$PERMIT_URL" --out "$SIGNALS_DIR" 2>&1) \
    && _log INFO "permits: $PERMIT_COUNT" \
    || _log WARN "permit normalization failed: $PERMIT_COUNT"
else
  _log WARN "permits: no Ren reply, skipping"
fi

# --- Source 2: demand-side scrape/search (Reddit, Kijiji), Hermes-structured.
# Independent of the permit step above — a Hermes/model outage here no longer
# blocks the permit source from having already written its signals.
if [[ "${DRY_RUN:-0}" == "1" ]]; then
  STRUCTURED=$(cat "${CTR}/scripts/tests/fixtures/hermes_signals_good.json")
else
  # Pinned queries/URLs from config -> Ren's deterministic lane (no LLM query
  # derivation; see network_coordinator daemon.py deterministic_fetch).
  FETCH_BODY=$(python3 -c "
import yaml
cfg = yaml.safe_load(open('${CTR}/config.yaml'))
queries = [s['query'] for s in cfg['sources'] if 'query' in s]
urls    = [s['url'] for s in cfg['sources'] if 'url' in s]
parts = []
if queries: parts.append('SEARCH_QUERIES:\n' + '\n'.join(queries))
if urls:    parts.append('SCRAPE_URLS:\n' + '\n'.join(urls))
print('\n\n'.join(parts))")
  REQ_ID="ctr-scan-$(date +%s)"
  REQ_FILE=$(mktemp -t ctr_scan_req.XXXXXX)
  python3 - "$REQ_ID" "$FETCH_BODY" <<'PYEOF' > "$REQ_FILE"
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.scanner",
  "to": "system.network_coordinator",
  "subject": "Demand signals: Edmonton residential electrical",
  "body": sys.argv[2],
  "thread": None, "type": "request", "ts": datetime.datetime.now().astimezone().isoformat()}))
PYEOF
  if ! python3 "${SCRIPTS_DIR}/bus.py" send "$REQ_FILE"; then
    _log WARN "demand-signal fetch: Ren send failed"
    rm -f "$REQ_FILE"
    STRUCTURED=""
  else
    rm -f "$REQ_FILE"
    REN_REPLY=$(_await_reply "$REQ_ID")
    if [[ -z "$REN_REPLY" ]]; then
      _log WARN "no Ren reply for demand-signal fetch"
      STRUCTURED=""
    else
      PROMPT="Below are scraped web pages, each under an '=== <url> ===' header. Extract DEMAND-side signals only: individual homeowners asking for electrical/EV-charger work (requests, recommendations, quotes wanted). SKIP supply-side content: contractors advertising, products for sale, news. Return a JSON array of objects with fields: summary, url (the specific post/listing URL if visible in the content, else the block header URL), area, urgency (asap|this_week|this_month|flexible|unknown), posted_at. Empty array if no demand signals. Return ONLY valid JSON.

$REN_REPLY"
      STRUCTURED=$(hermes_call_with_retry 3 120 15 -- python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$PROMPT" --tier precision) \
        || { _log WARN "hermes structuring failed"; STRUCTURED=""; }
    fi
  fi
fi

if [[ -n "${STRUCTURED:-}" ]]; then
  COUNT=$(printf '%s' "$STRUCTURED" | python3 "${CTR}/scripts/signals.py" --niche "$NICHE" --out "$SIGNALS_DIR" 2>&1) \
    && _log INFO "$COUNT" \
    || _log WARN "signal normalization failed: $COUNT"
fi

mkdir -p "${OS_ROOT}/system/state"
date +%s > "${OS_ROOT}/system/state/contracting_scan_last"
_log INFO "scan complete"
