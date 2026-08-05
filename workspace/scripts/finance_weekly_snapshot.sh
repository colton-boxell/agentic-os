#!/usr/bin/env bash
# finance_weekly_snapshot.sh — Sunday-evening net-worth / cash-flow delta → Telegram.
# Parses the two newest processed financial statements; pure local computation.
# Cron: 30 18 * * 0 ${WORKSPACE}/scripts/finance_weekly_snapshot.sh >> /opt/data/agentic-os-root/system/logs/finance_weekly_snapshot.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
LOG_TAG="[finance_weekly_snapshot]"

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${OS_ROOT}/system/scripts/lib/common.sh"
with_lock finance_weekly_snapshot

echo "$LOG_TAG Starting at $(date '+%F %T')"

if ! MSG=$(OS_ROOT="$OS_ROOT" /usr/bin/python3 - <<'PYEOF'
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

processed = Path(os.environ["OS_ROOT"]) / "data" / "finance" / "processed"
statements = sorted(processed.glob("financial_statement_2*.md"))  # excludes _latest
if not statements:
    print("💰 Finance snapshot: no processed statements found — run the finance pipeline.")
    sys.exit(0)

FIELDS = {
    "net_worth": re.compile(r"Net Worth:?\*?\*?\s*\$?(-?[\d,]+\.?\d*)"),
    "total_revenue": re.compile(r"Total Revenue\*?\*?:?\s*\*?\*?\$(-?[\d,]+\.?\d*)"),
    "total_expenses": re.compile(r"Total Expenses\*?\*?:?\s*\*?\*?\$(-?[\d,]+\.?\d*)"),
    "net_income": re.compile(r"Net Income\*?\*?:?\s*\*?\*?\$(-?[\d,]+\.?\d*)"),
    "cash": re.compile(r"Cash & Cash Equivalents[^:]*:\s*\$(-?[\d,]+\.?\d*)"),
}
STAMP = re.compile(r"financial_statement_(\d{8})_\d+\.md")


def parse(path):
    text = path.read_text()
    vals = {}
    for key, rx in FIELDS.items():
        m = rx.search(text)
        vals[key] = float(m.group(1).replace(",", "")) if m else None
    m = STAMP.search(path.name)
    vals["date"] = datetime.strptime(m.group(1), "%Y%m%d").date() if m else None
    return vals


latest = parse(statements[-1])
prev = parse(statements[-2]) if len(statements) >= 2 else None

lines = [f"💰 Finance snapshot — statement of {latest['date']}"]
if latest["date"] and latest["date"] < (datetime.now().date() - timedelta(days=14)):
    lines.append(f"⚠️ Latest statement is {(datetime.now().date() - latest['date']).days} days old — run the finance pipeline.")

LABELS = [
    ("net_worth", "Net worth"),
    ("cash", "Cash"),
    ("total_revenue", "Revenue (YTD)"),
    ("total_expenses", "Expenses (YTD)"),
    ("net_income", "Net income (YTD)"),
]
for key, label in LABELS:
    cur = latest.get(key)
    if cur is None:
        lines.append(f"{label}: not found in statement")
        continue
    if prev and prev.get(key) is not None and prev["date"] != latest["date"]:
        delta = cur - prev[key]
        lines.append(f"{label}: ${cur:,.2f} ({delta:+,.2f} since {prev['date']})")
    else:
        lines.append(f"{label}: ${cur:,.2f}")

if prev is None:
    lines.append("(single statement on file — deltas start next run)")

print("\n".join(lines))
PYEOF
); then
  echo "$LOG_TAG ERROR: snapshot generation failed" >&2
  telegram_send "⚠️ Vera alert: finance weekly snapshot failed to generate." || true
  exit 1
fi

# Per-stream revenue/cost ledger (data/finance/{revenue,cost}_ledger.csv) —
# the number GOAL.md's "harvest or park" gates and the docs/TODO.md monthly
# re-derive need. Fails soft: a broken ledger must not block the higher-value
# net-worth message above.
if python3 "${OS_ROOT}/workspace/accounting_and_forecast_new/scripts/ledger.py" report >/dev/null 2>&1; then
  LEDGER_BLOCK=$(OS_ROOT="$OS_ROOT" /usr/bin/python3 - <<'PYEOF2'
import json
import os
from pathlib import Path

p = Path(os.environ["OS_ROOT"]) / "data" / "finance" / "streams_pnl.json"
d = json.loads(p.read_text())
lines = ["", "📊 Stream P&L (net)"]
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
PYEOF2
)
  MSG="$MSG"$'\n'"$LEDGER_BLOCK"
  emit_event write ok "streams_pnl"
else
  echo "$LOG_TAG WARNING: stream P&L rollup failed, sending snapshot without it" >&2
  MSG="$MSG"$'\n\n⚠️ Stream P&L unavailable — check ledger.py'
  emit_event write error "streams_pnl"
fi

if telegram_send "$MSG"; then
  echo "$LOG_TAG Done — snapshot sent (${#MSG} chars)"
else
  echo "$LOG_TAG ERROR: Telegram delivery failed" >&2
  exit 1
fi
