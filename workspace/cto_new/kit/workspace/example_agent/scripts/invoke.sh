#!/usr/bin/env bash
# invoke.sh — example_agent script-mode invoke.
# Called by Vera's bus_routing when invoke.script is set.
# BUS_MESSAGE env var contains the JSON message that triggered this run.
set -euo pipefail

OS_ROOT="${OS_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"
OUTPUT_DIR="$OS_ROOT/data/example_agent"
LOG_FILE="$OS_ROOT/system/logs/example_agent.log"
TS=$(date -Iseconds)

mkdir -p "$OUTPUT_DIR"

log() { echo "[$TS] [INFO] [example.agent] $*" | tee -a "$LOG_FILE"; }

log "=== example_agent start ==="
log "BUS_MESSAGE present: ${BUS_MESSAGE:+yes}"

# Parse subject from bus message if present
SUBJECT=""
if [[ -n "${BUS_MESSAGE:-}" ]]; then
  SUBJECT=$(echo "$BUS_MESSAGE" | python3 -c "import json,sys; print(json.load(sys.stdin).get('subject',''))" 2>/dev/null || echo "")
  log "Received message: subject='$SUBJECT'"
fi

# Write output
OUTPUT_FILE="$OUTPUT_DIR/run_$(date +%Y%m%dT%H%M%S).json"
python3 - <<PYEOF
import json, os
from datetime import datetime
out = {
    "agent": "example.agent",
    "ts": "$TS",
    "subject": "$SUBJECT",
    "status": "ok",
    "note": "Example agent ran successfully."
}
with open("$OUTPUT_FILE", "w") as f:
    json.dump(out, f, indent=2)
print(f"[example.agent] Output written: $OUTPUT_FILE")
PYEOF

log "=== example_agent end ==="
