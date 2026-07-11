#!/bin/bash
set -euo pipefail

# Campaigns — Campaign Manager Agent
# Reads leads, drafts campaign briefs, notifies CMO

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
LOG_FILE="${OS_ROOT}/system/logs/sales.campaigns.log"
LEADS_DIR="${OS_ROOT}/data/sales/leads"
CAMPAIGNS_DIR="${OS_ROOT}/data/sales/campaigns"
BUS_DIR="${OS_ROOT}/system/bus"

# Source common helpers
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${SCRIPTS_DIR}/lib/common.sh"

mkdir -p "$CAMPAIGNS_DIR" "$(dirname "$LOG_FILE")"

# Single-instance guard
with_lock sales.campaigns

_log() {
  local level="${1:-INFO}"
  local msg="$2"
  local ts
  ts=$(date -Iseconds)
  echo "[$ts] [$level] [sales.campaigns] $msg" | tee -a "$LOG_FILE"
}

_log "INFO" "Campaigns brief generation pass started"

# Find latest leads file
LATEST_LEADS=$(ls -1t "$LEADS_DIR"/leads_*.json 2>/dev/null | head -1)

if [[ -z "$LATEST_LEADS" ]]; then
  _log "WARN" "No leads file found; exiting"
  exit 0
fi

_log "INFO" "Reading leads: $LATEST_LEADS"

# Filter to high-fit, group by segment
export LATEST_LEADS
GROUPED=$(python3 << 'PYTHON_GROUP'
import json, os
leads = json.load(open(os.environ["LATEST_LEADS"]))
high_fit = [l for l in leads if l.get("icp_fit") == "high"]
by_segment = {}
for lead in high_fit:
  seg = lead.get("market_segment", "unknown")
  if seg not in by_segment:
    by_segment[seg] = []
  by_segment[seg].append(lead)

# Only process segments with 2+ leads
for seg, leads_in_seg in list(by_segment.items()):
  if len(leads_in_seg) < 2:
    del by_segment[seg]

# Output as JSON for bash to parse
print(json.dumps(by_segment))
PYTHON_GROUP
)

_log "INFO" "Grouped leads; processing segments"

# For each segment, generate campaign brief
export GROUPED="$GROUPED"
export CAMPAIGNS_DIR="$CAMPAIGNS_DIR"
export SCRIPTS_DIR="$SCRIPTS_DIR"

python3 << 'EOF'
import json, subprocess, os, sys
from datetime import datetime

grouped = json.loads(os.environ["GROUPED"])
campaigns_dir = os.environ["CAMPAIGNS_DIR"]
scripts_dir = os.environ["SCRIPTS_DIR"]

brief_count = 0

for segment, leads_in_seg in grouped.items():
  # Build prompt for Hermes
  leads_text = "\n".join([f"- {l.get('contact_signals', [])[0] if l.get('contact_signals') else 'no signals'} ({l.get('source', '')})" for l in leads_in_seg])

  prompt = f"""Draft a campaign brief for this market segment: {segment}

Leads in segment:
{leads_text}

Return JSON object with fields: id (unique), target_segment, channel (linkedin/email/content/seo/mixed), objective, key_messages (array of 3), cta, seo_keywords (array of 5-7), status=draft, created_at (ISO8601).

Ensure all fields match the campaign_brief schema."""

  # Call Hermes
  result = subprocess.run(
    ["python3", os.path.join(scripts_dir, "hermes_lite.py"), "-q", prompt],
    capture_output=True, text=True
  )

  if result.returncode != 0:
    print(f"ERROR: Hermes failed for segment {segment}", file=sys.stderr)
    continue

  brief_json = result.stdout.strip()

  # Validate before writing — never persist unparseable output
  try:
    json.loads(brief_json)
  except json.JSONDecodeError as e:
    print(f"ERROR: Hermes returned invalid JSON for segment {segment}: {e}", file=sys.stderr)
    continue

  # Write brief
  safe_segment = segment.replace(" ", "_").replace("/", "_")[:20]
  brief_file = f"{campaigns_dir}/campaign_brief_{safe_segment}_{datetime.now().strftime('%Y-%m-%d')}.json"

  with open(brief_file, "w") as f:
    f.write(brief_json)

  brief_count += 1
  print(f"[OK] Campaign brief written: {brief_file}")

print(f"Total briefs: {brief_count}")
EOF


BRIEF_COUNT=$(ls -1 "$CAMPAIGNS_DIR"/campaign_brief_*.json 2>/dev/null | wc -l)

_log "INFO" "$BRIEF_COUNT campaign briefs written, notifying CMO"

# Send notification to CMO
CMO_MSG="{
  \"id\": \"campaigns-$(date +%s)\",
  \"from\": \"sales.campaigns\",
  \"to\": \"growth.cmo\",
  \"subject\": \"Campaign briefs ready for review\",
  \"body\": \"$BRIEF_COUNT campaign briefs drafted and written to $CAMPAIGNS_DIR. Each brief includes target segment, channel strategy, key messages, CTA, and SEO keywords. Please review for brand alignment and approve for publication.\",
  \"thread\": null,
  \"type\": \"request\",
  \"ts\": \"$(date -Iseconds)\"
}"

echo "$CMO_MSG" > /tmp/cmo_notification.json
python3 "${SCRIPTS_DIR}/bus.py" send /tmp/cmo_notification.json 2>/dev/null || _log "WARN" "Failed to send CMO bus message"

_log "INFO" "Campaigns brief generation pass complete"
