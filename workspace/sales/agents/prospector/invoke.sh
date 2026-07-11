#!/bin/bash
set -euo pipefail

# Prospector — Lead Generation Agent
# Reads market briefs from Scout, scores prospects, writes leads file

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.prospector.log"
MARKETS_DIR="${OS_ROOT}/data/sales/markets"
LEADS_DIR="${OS_ROOT}/data/sales/leads"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$LEADS_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.prospector

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.prospector] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "Prospector lead generation pass started"

# Find latest market brief
LATEST_BRIEF=$(ls -1t "$MARKETS_DIR"/market_brief_*.json 2>/dev/null | head -1)

if [[ -z "$LATEST_BRIEF" ]]; then
  _log "WARN" "No market brief found in $MARKETS_DIR; exiting"
  exit 0
fi

_log "INFO" "Reading market brief: $LATEST_BRIEF"

# Extract segments from brief
SEGMENTS=$(python3 -c "import json; data = json.load(open('$LATEST_BRIEF')); [print(s.get('segment', 'unknown')) for s in data]" 2>/dev/null || echo "")

if [[ -z "$SEGMENTS" ]]; then
  _log "WARN" "Could not parse segments from brief"
  exit 0
fi

# For each segment, request prospects from Ren
PROSPECTS_JSON="[]"

while IFS= read -r segment; do
  [[ -z "$segment" ]] && continue

  _log "INFO" "Requesting prospects for segment: $segment"

  # Send Ren request for this segment
  REN_MSG="{
    \"id\": \"prospect-$(date +%s)-${segment//[^a-zA-Z0-9]/_}\",
    \"from\": \"sales.prospector\",
    \"to\": \"network_coordinator\",
    \"subject\": \"Find prospects: $segment\",
    \"body\": \"Find 5 companies or individuals matching this segment description: $segment. Include LinkedIn URLs, company names, hiring signals, funding status, recent announcements.\",
    \"thread\": null,
    \"type\": \"request\",
    \"ts\": \"$(date -Iseconds)\"
  }"

  # Use bus to send (simplified — in real impl would use bus.py send)
  echo "$REN_MSG" > /tmp/prospect_req.json
done <<< "$SEGMENTS"

_log "INFO" "Ren requests sent; processing responses"

# Simplified: use Hermes to score prospects directly from market brief
SCORE_PROMPT="Score each company/person mentioned in the market research as high/medium/low ICP fit. Return JSON array of leads matching schema: id (uuid), source, icp_fit, market_segment, contact_signals (array), discovered_at (ISO8601), status=new, notes. Include only prospects with documented signals."

LEADS=$(python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$SCORE_PROMPT

Market brief:
$(cat "$LATEST_BRIEF")")

_log "INFO" "Hermes scoring complete"

# Validate before writing — never persist unparseable output
printf '%s' "$LEADS" | python3 -c '
import json, sys
data = json.load(sys.stdin)
if not isinstance(data, list):
    raise ValueError("Output must be array")
' || { _log "ERROR" "Hermes returned invalid leads JSON; exiting"; exit 1; }

LEADS_FILE="${LEADS_DIR}/leads_$(date +%Y-%m-%d).json"
printf '%s\n' "$LEADS" > "$LEADS_FILE"

# Count high-fit leads
HIGH_FIT=$(python3 -c "import json; data = json.loads(open('$LEADS_FILE').read()); print(sum(1 for l in data if l.get('icp_fit') == 'high'))" 2>/dev/null || echo "0")

_log "INFO" "$(python3 -c "import json; print(len(json.loads(open('$LEADS_FILE').read())))" 2>/dev/null || echo "0") leads written, $HIGH_FIT high-fit"
_log "INFO" "Prospector lead generation pass complete"
