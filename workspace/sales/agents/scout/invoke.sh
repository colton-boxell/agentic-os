#!/bin/bash
set -euo pipefail

# Scout — Market Research Agent
# Discovers market segments and ICP profiles for current OS product streams
# Publishes weekly market briefs to data/sales/markets/

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.analyst.log"
MARKETS_DIR="${OS_ROOT}/data/sales/markets"
BUS_DIR="${OS_ROOT}/system/bus"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$MARKETS_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.analyst

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.analyst] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "Scout market research pass started"

# Read product streams from finance ledger (or hardcode fallback)
STREAMS="Agentic OS Starter Kit,Chinook Brief AI Series"
if [[ -f "${OS_ROOT}/data/finance/stream_ledger.csv" ]]; then
  STREAMS=$(cut -d, -f2 "${OS_ROOT}/data/finance/stream_ledger.csv" | tail -n +2 | sort -u | paste -sd ',' -)
fi

_log "INFO" "Product streams: $STREAMS"

# Read deployable capability names from the capability inventory (## headings)
CAPABILITIES=""
CAPABILITIES_FILE="${OS_ROOT}/workspace/sales/capabilities.md"
if [[ -f "$CAPABILITIES_FILE" ]]; then
  CAPABILITIES=$(grep '^## ' "$CAPABILITIES_FILE" | sed 's/^## //' | paste -sd ',' -)
  _log "INFO" "Capabilities: $CAPABILITIES"
fi

# Send Ren bus request for market research
SCOUT_ID="scout-$(date +%s)"
REN_MSG="{
  \"id\": \"$SCOUT_ID\",
  \"from\": \"sales.analyst\",
  \"to\": \"devops.network_coordinator\",
  \"subject\": \"Market research: ICPs, gaps, underserved segments, new channels\",
  \"body\": \"Research demand for these product streams AND deployable capabilities. Return: top 5 ICPs per stream, 3 competitor gaps, 5 underserved market segments, plus demand signals for new channels (content-audience traffic plays, freelance/automation marketplaces) matched to a capability. Streams: $STREAMS. Capabilities: $CAPABILITIES\",
  \"thread\": null,
  \"type\": \"request\",
  \"ts\": \"$(date -Iseconds)\"
}"

REN_INBOX="${BUS_DIR}/sales.analyst/inbox"
mkdir -p "$REN_INBOX"

# Save and send the message
echo "$REN_MSG" > /tmp/scout_ren_req.json
if ! python3 "${SCRIPTS_DIR}/bus.py" send /tmp/scout_ren_req.json 2>/dev/null; then
  _log "WARN" "Failed to send Ren request; exiting"
  exit 0
fi

_log "INFO" "Ren request sent, polling inbox for reply"

# Poll for the reply to THIS request (up to 180s — Ren rate-limits upstream calls).
# Reply filenames embed the request id (re-<request-id>-<ts>); matching on it
# prevents consuming stale replies left over from earlier runs.
REN_REPLY=""
for i in {1..36}; do
  sleep 5
  REPLY_FILE=$(ls -1t "$REN_INBOX"/re-"${SCOUT_ID}"-*.json 2>/dev/null | head -1 || true)
  if [[ -n "$REPLY_FILE" ]]; then
    REN_REPLY=$(python3 -c "import sys, json; print(json.load(open(sys.argv[1])).get('body', ''))" "$REPLY_FILE")
    # Archive the consumed reply so it can't be re-read by a later run
    mkdir -p "${REN_INBOX}/../processed"
    mv "$REPLY_FILE" "${REN_INBOX}/../processed/"
    break
  fi
done

if [[ -z "$REN_REPLY" ]]; then
  _log "WARN" "No Ren reply received; exiting"
  exit 0
fi

_log "INFO" "Ren reply received, ${#REN_REPLY} chars"

# Pipe Ren output through Hermes for structuring
HERMES_PROMPT="Extract structured market segments and ICP profiles from this research. Return JSON array of objects with fields: segment, icp_description, pain_points (array), estimated_audience_size, evidence_url. Return ONLY valid JSON."

FULL_PROMPT="$HERMES_PROMPT

Research data:
$REN_REPLY"

STRUCTURED=$(python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$FULL_PROMPT")

_log "INFO" "Hermes structured output: ${#STRUCTURED} chars"

# Validate JSON (via stdin — heredoc interpolation breaks on quotes/backslashes)
printf '%s' "$STRUCTURED" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    if not isinstance(data, list):
        raise ValueError("Output must be array")
    print(f"Valid JSON array with {len(data)} objects")
except (json.JSONDecodeError, ValueError) as e:
    print(f"JSON error: {e}", file=sys.stderr)
    sys.exit(1)
' || { _log "ERROR" "Invalid JSON output"; exit 1; }

# Write market brief
BRIEF_FILE="${MARKETS_DIR}/market_brief_$(date +%Y-%m-%d).json"
echo "$STRUCTURED" > "$BRIEF_FILE"

# Count segments
SEGMENT_COUNT=$(python3 -c "import json; print(len(json.loads(open('$BRIEF_FILE').read())))")

_log "INFO" "$SEGMENT_COUNT segments written to $BRIEF_FILE"
_log "INFO" "Scout market research pass complete"
