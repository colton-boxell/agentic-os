#!/usr/bin/env bash
# platform_pnl_weekly.sh — Sunday-evening per-stream revenue/cost P&L → Telegram.
# Pure local computation via workspace/platform_accounting/scripts/ledger.py.
# Cron: 30 18 * * 0 ${WORKSPACE}/scripts/platform_pnl_weekly.sh >> /opt/data/agentic-os-root/system/logs/platform_pnl_weekly.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
LOG_TAG="[platform_pnl_weekly]"

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${OS_ROOT}/system/scripts/lib/common.sh"
with_lock platform_pnl_weekly

echo "$LOG_TAG Starting at $(date '+%F %T')"

# Per-stream revenue/cost ledger (data/finance/{revenue,cost}_ledger.csv) —
# the number GOAL.md's "harvest or park" gates and the docs/TODO.md monthly
# re-derive need.
if python3 "${OS_ROOT}/workspace/platform_accounting/scripts/ledger.py" report >/dev/null 2>&1; then
  MSG=$(OS_ROOT="$OS_ROOT" /usr/bin/python3 - <<'PYEOF'
import json
import os
from pathlib import Path

p = Path(os.environ["OS_ROOT"]) / "data" / "finance" / "streams_pnl.json"
d = json.loads(p.read_text())
lines = [f"📊 Platform stream P&L — generated {d['generated']}"]
for s, v in d["streams"].items():
    lines.append(
        f"  {s}: 30d ${v['30d']['net']:,.2f} | YTD ${v['ytd']['net']:,.2f} "
        f"| life ${v['lifetime']['net']:,.2f}"
    )
t = d["total"]
lines.append(
    f"  total: 30d ${t['30d']['net']:,.2f} | YTD ${t['ytd']['net']:,.2f} "
    f"| life ${t['lifetime']['net']:,.2f}"
)
print("\n".join(lines))
PYEOF
)
  emit_event write ok "streams_pnl"
else
  echo "$LOG_TAG ERROR: stream P&L rollup failed" >&2
  MSG="⚠️ Vera alert: platform stream P&L unavailable — check ledger.py"
  emit_event write error "streams_pnl"
fi

if telegram_send "$MSG"; then
  echo "$LOG_TAG Done — snapshot sent (${#MSG} chars)"
else
  echo "$LOG_TAG ERROR: Telegram delivery failed" >&2
  exit 1
fi
