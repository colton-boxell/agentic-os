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

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "$SIGNALS_DIR" "$(dirname "$LOG_FILE")"
with_lock contracting.scanner

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.scanner] $2" | tee -a "$LOG_FILE"; }

NICHE=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche'])")
_log INFO "scan started niche=$NICHE dry_run=${DRY_RUN:-0}"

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
  INBOX="${BUS_DIR}/contracting.scanner/inbox"
  mkdir -p "$INBOX"
  REQ_FILE=$(mktemp -t ctr_scan_req.XXXXXX)
  python3 - "$REQ_ID" "$FETCH_BODY" <<'PYEOF' > "$REQ_FILE"
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.scanner",
  "to": "system.network_coordinator",
  "subject": "Demand signals: Edmonton residential electrical",
  "body": sys.argv[2],
  "thread": None, "type": "request", "ts": datetime.datetime.now().astimezone().isoformat()}))
PYEOF
  python3 "${SCRIPTS_DIR}/bus.py" send "$REQ_FILE" || { _log WARN "Ren send failed; exiting"; rm -f "$REQ_FILE"; exit 0; }
  rm -f "$REQ_FILE"
  REN_REPLY=""
  for i in {1..36}; do
    sleep 5
    REPLY_FILE=$(ls -1t "$INBOX"/re-"${REQ_ID}"-*.json 2>/dev/null | head -1 || true)
    if [[ -n "$REPLY_FILE" ]]; then
      REN_REPLY=$(python3 -c "import sys, json; print(json.load(open(sys.argv[1])).get('body',''))" "$REPLY_FILE")
      mkdir -p "${BUS_DIR}/contracting.scanner/processed"
      mv "$REPLY_FILE" "${BUS_DIR}/contracting.scanner/processed/"
      break
    fi
  done
  [[ -n "$REN_REPLY" ]] || { _log WARN "no Ren reply; exiting"; exit 0; }
  PROMPT="Below are scraped web pages, each under an '=== <url> ===' header. Extract DEMAND-side signals only: individual homeowners asking for electrical/EV-charger work (requests, recommendations, quotes wanted). SKIP supply-side content: contractors advertising, products for sale, news. Return a JSON array of objects with fields: summary, url (the specific post/listing URL if visible in the content, else the block header URL), area, urgency (asap|this_week|this_month|flexible|unknown), posted_at. Empty array if no demand signals. Return ONLY valid JSON.

$REN_REPLY"
  STRUCTURED=$(hermes_call_with_retry 3 120 15 -- python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$PROMPT" --tier precision) \
    || { _log ERROR "hermes structuring failed"; exit 1; }
fi

COUNT=$(printf '%s' "$STRUCTURED" | python3 "${CTR}/scripts/signals.py" --niche "$NICHE" --out "$SIGNALS_DIR") \
  || { _log ERROR "signal normalization failed"; exit 1; }
_log INFO "$COUNT"

mkdir -p "${OS_ROOT}/system/state"
date +%s > "${OS_ROOT}/system/state/contracting_scan_last"
_log INFO "scan complete"
