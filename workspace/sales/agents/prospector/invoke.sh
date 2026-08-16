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
SEGMENTS=$(python3 -c "import json; data = json.load(open('$LATEST_BRIEF')); [print(s.get('segment', 'unknown')) for s in data]") || {
  _log "WARN" "Failed to parse segments from $LATEST_BRIEF; exiting"
  exit 0
}

if [[ -z "$SEGMENTS" ]]; then
  _log "INFO" "0 segments found in brief; exiting"
  exit 0
fi

# Generate leads from market brief via model inference.
# Note: Ren-grounded web research is not wired in this pass — leads are
# model-inferred from the brief text. The "source" field on each lead is
# set to "model-inferred" so downstream handoff and human review can
# distinguish these from Ren-sourced leads.
_log "INFO" "Generating leads from market brief via model inference (no web grounding)"

SCORE_PROMPT="Score each company/person mentioned in the market research as high/medium/low ICP fit. Return JSON array of leads matching schema: id (uuid), source, icp_fit, market_segment, contact_signals (array), discovered_at (ISO8601), status=new, notes. Include only prospects with documented signals."

LEADS=$(python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$SCORE_PROMPT

Market brief:
$(cat "$LATEST_BRIEF")")

_log "INFO" "Hermes scoring complete"

# Validate and inject source="model-inferred" before writing — never persist unparseable output
LEADS=$(printf '%s' "$LEADS" | python3 -c '
import json, sys
data = json.load(sys.stdin)
if not isinstance(data, list):
    raise ValueError("Output must be array")
# Stamp every lead so downstream can distinguish model-inferred from Ren-sourced
for lead in data:
    lead["source"] = "model-inferred"
print(json.dumps(data))
') || { _log "ERROR" "Hermes returned invalid leads JSON; exiting"; exit 1; }

LEADS_FILE="${LEADS_DIR}/leads_$(date +%Y-%m-%d).json"
printf '%s\n' "$LEADS" > "$LEADS_FILE"

# Count high-fit leads
HIGH_FIT=$(python3 -c "import json; data = json.loads(open('$LEADS_FILE').read()); print(sum(1 for l in data if l.get('icp_fit') == 'high'))") || {
  _log "WARN" "Failed to count high-fit leads from $LEADS_FILE"
  HIGH_FIT=0
}

LEAD_COUNT=$(python3 -c "import json; print(len(json.loads(open('$LEADS_FILE').read())))") || {
  _log "WARN" "Failed to count total leads from $LEADS_FILE"
  LEAD_COUNT=0
}

_log "INFO" "$LEAD_COUNT leads written (source=model-inferred), $HIGH_FIT high-fit"

# CRM handoff: open a deal for each high-fit lead (replaces the dead-end status="new")
python3 -c "
import json
data = json.loads(open('$LEADS_FILE').read())
for lead in data:
    if lead.get('icp_fit') == 'high' and lead.get('id'):
        print(lead['id'])
" | while read -r LEAD_ID; do
  python3 "${SCRIPTS_DIR}/crm.py" open "$LEAD_ID" --agent sales.prospector --product-type kit \
    >> "$LOG_FILE" 2>&1 || _log "WARN" "crm.py open failed for lead $LEAD_ID"
done

_log "INFO" "Prospector lead generation pass complete"
