#!/bin/bash
set -euo pipefail

# Handoff — Route qualified leads to production staff
# Reads qualified leads, packages as opportunities, sends to engineering.lead or sales.cmo

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.handoff.log"
LEADS_DIR="${OS_ROOT}/data/sales/leads"
MARKETS_DIR="${OS_ROOT}/data/sales/markets"
HANDOFF_DIR="${OS_ROOT}/data/sales/handoff"
BUS_DIR="${OS_ROOT}/system/bus"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$HANDOFF_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.handoff

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.handoff] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "Lead handoff pass started"

# Python blocks below read these from the environment
export LEADS_DIR MARKETS_DIR HANDOFF_DIR SCRIPTS_DIR LOG_FILE

# Collect all qualified leads
QUALIFIED_LEADS=$(python3 << 'PYTHON_QUALIFY'
import json
import os
from pathlib import Path

leads_dir = os.environ.get("LEADS_DIR", ".")
qualified = []

for leads_file in sorted(Path(leads_dir).glob("leads_*.json")):
  try:
    data = json.load(open(leads_file))
    for lead in data:
      if lead.get("status") == "qualified":
        lead["_source_file"] = str(leads_file)
        qualified.append(lead)
  except (json.JSONDecodeError, OSError) as e:
    import sys
    print(f"[handoff] WARN: skipping {leads_file}: {e}", file=sys.stderr)
    continue

print(json.dumps(qualified))
PYTHON_QUALIFY
)

QUALIFIED_COUNT=$(printf '%s' "$QUALIFIED_LEADS" | python3 -c "import json, sys; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")

_log "INFO" "Found $QUALIFIED_COUNT qualified leads"

if [[ "$QUALIFIED_COUNT" == "0" ]]; then
  _log "INFO" "No qualified leads to handoff; exiting"
  exit 0
fi

# Process each qualified lead
export QUALIFIED_LEADS
python3 << 'PYTHON_HANDOFF'
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

EDMONTON = ZoneInfo("America/Edmonton")

leads = json.loads(os.environ.get("QUALIFIED_LEADS", "[]"))
markets_dir = os.environ.get("MARKETS_DIR", ".")
handoff_dir = os.environ.get("HANDOFF_DIR", ".")
log_file = os.environ.get("LOG_FILE", ".")

# Load latest market brief for context
latest_brief = sorted(Path(markets_dir).glob("market_brief_*.json"), reverse=True)[0] if list(Path(markets_dir).glob("market_brief_*.json")) else None
market_context = {}
if latest_brief:
  try:
    briefs = json.load(open(latest_brief))
    market_context = {b.get("segment"): b for b in briefs}
  except (json.JSONDecodeError, OSError) as e:
    import sys
    print(f"[handoff] WARN: could not load market brief {latest_brief}: {e}", file=sys.stderr)

passed_count = 0

for lead in leads:
  lead_id = lead.get("id", str(uuid.uuid4()))
  segment = lead.get("market_segment", "unknown")

  # Infer assignee based on product fit (simplified heuristic)
  # In real impl, would have more sophisticated logic
  assignee = "engineering.lead"  # Default to engineer for kit/product evaluation
  if "content" in segment.lower() or "research" in segment.lower():
    assignee = "sales.cmo"

  # Derive product_type from segment keyword
  segment_lower = segment.lower()
  if any(k in segment_lower for k in ["content", "research", "writing", "media"]):
    product_type = "content"
  elif any(k in segment_lower for k in ["automation", "engineering", "tech", "software"]):
    product_type = "automation"
  elif any(k in segment_lower for k in ["starter", "kit", "bundle"]):
    product_type = "kit"
  else:
    product_type = "unknown"

  # Derive estimated_value from icp_fit
  icp_fit = lead.get("icp_fit", "low")
  if icp_fit == "high":
    estimated_value = "$10k-25k ARR"
  elif icp_fit == "medium":
    estimated_value = "$3k-10k ARR"
  else:
    estimated_value = None  # unknown, sort last

  # Edmonton-offset timestamp
  ts = datetime.now(EDMONTON).isoformat()

  # Build opportunity object
  opportunity = {
    "id": str(uuid.uuid4()),
    "lead_id": lead_id,
    "product_type": product_type,
    "estimated_value": estimated_value,
    "evidence": lead.get("contact_signals", []),
    "recommended_action": f"Schedule discovery call to discuss {segment} use cases",
    "assignee": assignee,
    "created_at": ts
  }

  # Write opportunity file
  opp_file = Path(handoff_dir) / f"{lead_id}_opportunity.json"
  with open(opp_file, "w") as f:
    json.dump(opportunity, f, indent=2)

  # Send bus message to assignee
  bus_msg = {
    "id": f"opp-{uuid.uuid4()}",
    "from": "sales.prospector",
    "to": assignee,
    "subject": f"Qualified lead opportunity: {segment}",
    "body": f"Qualified lead from {segment} segment. Opportunity details at {opp_file}. Key signals: {', '.join(lead.get('contact_signals', [])[:2])}. ICP fit: {lead.get('icp_fit')}. Recommended next: {opportunity['recommended_action']}",
    "thread": None,
    "type": "request",
    "ts": ts
  }

  # Write bus message
  bus_req_path = Path("/tmp") / f"handoff_opp_{uuid.uuid4()}.json"
  with open(bus_req_path, "w") as f:
    json.dump(bus_msg, f)

  # Send via bus.py
  import subprocess
  subprocess.run(
    ["python3", os.path.join(os.environ.get("SCRIPTS_DIR", "."), "bus.py"), "send", str(bus_req_path)],
    capture_output=True
  )

  # Update lead status to 'passed' in source file
  source_file = lead.get("_source_file")
  if source_file and Path(source_file).exists():
    try:
      source_leads = json.load(open(source_file))
      for sl in source_leads:
        if sl.get("id") == lead_id:
          sl["status"] = "passed"
      with open(source_file, "w") as f:
        json.dump(source_leads, f, indent=2)
    except (json.JSONDecodeError, OSError) as e:
      import sys
      print(f"[handoff] WARN: could not update status in {source_file}: {e}", file=sys.stderr)

  passed_count += 1

print(f"Handoff complete: {passed_count} leads passed")
PYTHON_HANDOFF

# Refresh the ranked-opportunities rollup for human review
python3 "${OS_ROOT}/workspace/sales/scripts/rank_opportunities.py" \
  || _log "WARN" "rank_opportunities.py failed; rollup stale"

_log "INFO" "Handoff pass complete: $QUALIFIED_COUNT leads processed"
