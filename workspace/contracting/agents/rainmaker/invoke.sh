#!/bin/bash
set -euo pipefail
# Grace — contracting.rainmaker. Weekly contractor prospecting + outreach drafts.
# Drafts land in outreach/pending/ for Colton's approval — this script never sends.
# DRY_RUN=1 -> hardcoded fixture prospects (no network).

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
SCRIPTS_DIR="${OS_ROOT}/system/scripts"
CTR="${OS_ROOT}/workspace/contracting"
LOG_FILE="${OS_ROOT}/system/logs/contracting.log"
BUS_DIR="${OS_ROOT}/system/bus"

source "${SCRIPTS_DIR}/lib/common.sh"
mkdir -p "${OS_ROOT}/data/contracting/clients" "${OS_ROOT}/data/contracting/outreach/pending" "$(dirname "$LOG_FILE")"
with_lock contracting.rainmaker

_log() { echo "[$(date -Iseconds)] [${1:-INFO}] [contracting.rainmaker] $2" | tee -a "$LOG_FILE"; }

NICHE=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche'])")
NICHE_LABEL=$(python3 -c "import yaml; print(yaml.safe_load(open('${CTR}/config.yaml'))['niche_label'])")
_log INFO "rainmaker started niche=$NICHE dry_run=${DRY_RUN:-0}"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  STRUCTURED='[{"company":"Sparks Ltd","website":"https://sparksltd.ca","service_focus":"EV charger installs, panel upgrades","review_signal":"4.8 google"},{"company":"Volt Bros","website":"https://voltbros.ca","service_focus":"general residential","review_signal":"none"}]'
else
  REQ_ID="ctr-rain-$(date +%s)"
  INBOX="${BUS_DIR}/contracting.rainmaker/inbox"
  mkdir -p "$INBOX"
  REQ_FILE=$(mktemp -t ctr_rain_req.XXXXXX)
  python3 - "$REQ_ID" "$NICHE_LABEL" <<'PYEOF' > "$REQ_FILE"
import json, sys, datetime
print(json.dumps({"id": sys.argv[1], "from": "contracting.rainmaker",
  "to": "system.network_coordinator",
  "subject": "Contractor prospects: Edmonton residential electrical",
  "body": "Find Edmonton-area residential electrical contractors active in " + sys.argv[2] +
          ": company name, website, service focus, review presence. Public business info only.",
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
      mkdir -p "${BUS_DIR}/contracting.rainmaker/processed"
      mv "$REPLY_FILE" "${BUS_DIR}/contracting.rainmaker/processed/"
      break
    fi
  done
  [[ -n "$REN_REPLY" ]] || { _log WARN "no Ren reply; exiting"; exit 0; }
  PROMPT="Extract contractors as a JSON array of objects with fields: company, website, service_focus, review_signal. Return ONLY valid JSON.

$REN_REPLY"
  STRUCTURED=$(hermes_call_with_retry 3 120 15 -- python3 "${SCRIPTS_DIR}/hermes_lite.py" -q "$PROMPT" --tier precision) \
    || { _log ERROR "hermes structuring failed"; exit 1; }
fi

RESULT=$(python3 - "$STRUCTURED" "$NICHE" "$NICHE_LABEL" <<'PYEOF'
import json, sys, hashlib, re, datetime, pathlib
raw, niche, niche_label = sys.argv[1], sys.argv[2], sys.argv[3]
os_root = pathlib.Path("/opt/data/agentic-os-root")
try:
    rows = json.loads(raw)
    assert isinstance(rows, list)
except Exception:
    sys.exit("invalid hermes output")
now = datetime.datetime.now().astimezone()
existing_ids = set()
for f in (os_root / "data/contracting/clients").glob("clients_*.json"):
    existing_ids |= {c["id"] for c in json.loads(f.read_text())}
clients, drafts = [], 0
for r in rows:
    if not r.get("company"):
        continue
    cid = hashlib.sha1(r["company"].lower().encode()).hexdigest()[:12]
    if cid in existing_ids:
        continue
    fit = "high" if niche_label.lower() in (r.get("service_focus") or "").lower() else "medium"
    clients.append({"id": cid, "company": r["company"], "niche_fit": fit,
                    "contact": {"website": r.get("website", "")},
                    "pipeline_stage": "prospect", "pricing_model": None,
                    "delivery_preferences": "", "outreach_history": [],
                    "created_at": now.isoformat()})
    if fit == "high":
        slug = re.sub(r"[^a-z0-9]+", "_", r["company"].lower()).strip("_")
        d = os_root / f"data/contracting/outreach/pending/outreach_{slug}.md"
        d.write_text(f"# Outreach draft — {r['company']}\n\n"
                     f"(To: {r.get('website','?')} contact form / office email — Colton finds address)\n\n"
                     f"Hi — I'm an Edmonton 4th-year electrical apprentice building a lead service for "
                     f"{niche.replace('_',' ')} work. I have qualified homeowner requests in your area and "
                     f"I'd rather hand them to a good local shop than a national aggregator. "
                     f"First two are free so you can judge quality. Interested?\n")
        drafts += 1
out = os_root / f"data/contracting/clients/clients_{now:%Y-%m-%d}.json"
out.write_text(json.dumps(clients, indent=2))
print(f"prospects={len(clients)} drafts={drafts}")
PYEOF
) || { _log ERROR "prospect processing failed"; exit 1; }
_log INFO "$RESULT"
_log INFO "rainmaker complete"
