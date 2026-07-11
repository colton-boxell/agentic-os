#!/bin/bash
set -euo pipefail

# Scout — Market Research Agent
# Discovers market segments and ICP profiles for current OS product streams
# Publishes weekly market briefs to data/sales/markets/

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.scout.log"
MARKETS_DIR="${OS_ROOT}/data/sales/markets"
BUS_DIR="${OS_ROOT}/system/bus"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$MARKETS_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.scout

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.scout] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "Scout market research pass started"

# Read product streams from finance ledger (or hardcode fallback)
STREAMS="Agentic OS Starter Kit,Chinook Brief AI Series"
if [[ -f "${OS_ROOT}/data/finance/stream_ledger.csv" ]]; then
  STREAMS=$(cut -d, -f2 "${OS_ROOT}/data/finance/stream_ledger.csv" | tail -n +2 | sort -u | paste -sd ',' -)
fi

_log "INFO" "Product streams: $STREAMS"

# Send Ren bus request for market research
SCOUT_ID="scout-$(date +%s)"
REN_MSG="{
  \"id\": \"$SCOUT_ID\",
  \"from\": \"sales.scout\",
  \"to\": \"network_coordinator\",
  \"subject\": \"Market research: ICPs, gaps, underserved segments\",
  \"body\": \"Research the following product streams and return: top 5 ICPs for each, 3 competitor gaps, 5 underserved market segments. Streams: $STREAMS\",
  \"thread\": null,
  \"type\": \"request\",
  \"ts\": \"$(date -Iseconds)\"
}"

REN_INBOX="${BUS_DIR}/sales.scout/inbox"
mkdir -p "$REN_INBOX"

# Save and send the message (using python to format the JSON properly)
python3 - << 'PYTHON_SEND'
import json, sys, os, subprocess
from pathlib import Path

msg_text = sys.stdin.read()
msg = json.loads(msg_text)
tmp_file = Path("/tmp/scout_ren_req.json")
tmp_file.write_text(json.dumps(msg))

result = subprocess.run(
    ["python3", os.path.join(os.environ["OS_ROOT"], "system/scripts/bus.py"), "send", str(tmp_file)],
    capture_output=True, text=True
)
sys.exit(result.returncode)
PYTHON_SEND <<< "$REN_MSG"

_log "INFO" "Ren request sent, polling inbox for reply"

# Poll for Ren reply (up to 60 seconds)
REN_REPLY=""
for i in {1..12}; do
  sleep 5
  if ls "$REN_INBOX"/*.json 2>/dev/null | grep -q re-; then
    # Found a reply
    REN_REPLY=$(cat "$REN_INBOX"/re-*.json | python3 -c "import sys, json; print(json.load(sys.stdin).get('body', ''))")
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

STRUCTURED=$(python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$HERMES_PROMPT

Research data:
$REN_REPLY")

_log "INFO" "Hermes structured output: ${#STRUCTURED} chars"

# Validate JSON
python3 << 'VALIDATE_JSON' || { _log "ERROR" "Invalid JSON output"; exit 1; }
import json, sys
try:
  data = json.loads("""$STRUCTURED""")
  if not isinstance(data, list):
    raise ValueError("Output must be array")
  print(f"Valid JSON array with {len(data)} objects")
except json.JSONDecodeError as e:
  print(f"JSON error: {e}")
  sys.exit(1)
VALIDATE_JSON

# Write market brief
BRIEF_FILE="${MARKETS_DIR}/market_brief_$(date +%Y-%m-%d).json"
echo "$STRUCTURED" > "$BRIEF_FILE"

# Count segments
SEGMENT_COUNT=$(python3 -c "import json; print(len(json.loads(open('$BRIEF_FILE').read())))")

_log "INFO" "$SEGMENT_COUNT segments written to $BRIEF_FILE"
_log "INFO" "Scout market research pass complete"
