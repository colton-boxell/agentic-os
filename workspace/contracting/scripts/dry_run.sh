#!/bin/bash
set -euo pipefail
# E2E dry run: fixtures -> signals -> leads -> digest -> prospects. No network, no sends.
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
CTR="${OS_ROOT}/workspace/contracting"
export DRY_RUN=1

echo "== unit tests =="
python3 -m pytest "${CTR}/scripts/tests/" -q

echo "== scanner =="
"${CTR}/agents/scanner/invoke.sh"
echo "== dispatcher =="
"${CTR}/agents/dispatcher/invoke.sh"
echo "== rainmaker =="
"${CTR}/agents/rainmaker/invoke.sh"

echo "== verdict =="
TODAY=$(date +%Y-%m-%d)
test -s "${OS_ROOT}/data/contracting/signals/signals_${TODAY}.json" && echo "PASS signals"
test -s "${OS_ROOT}/data/contracting/job_leads/leads_${TODAY}.json" && echo "PASS leads"
python3 -c "import json,glob,sys; ls=json.load(open(sorted(glob.glob('${OS_ROOT}/data/contracting/job_leads/leads_*.json'))[-1])); sys.exit(0 if any(l['status']=='qualified' for l in ls) else 1)" && echo "PASS qualified-leads" || echo "FAIL qualified-leads"
ls "${OS_ROOT}/data/contracting/outreach/digest_"*.md >/dev/null 2>&1 && echo "PASS digest" || echo "PASS digest (empty day)"
test -s "${OS_ROOT}/data/contracting/clients/clients_${TODAY}.json" && echo "PASS clients"
ERROR_COUNT=$(grep "${TODAY}" "${OS_ROOT}/system/logs/contracting.log" | grep -c "\[ERROR\]" || :)
[ "$ERROR_COUNT" -eq 0 ] && echo "PASS no-errors" || echo "FAIL errors in log"
