#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# trading_close.sh — End-of-day trading snapshot: performance report + position summary.
# Runs at 14:05 MDT Mon–Fri, after the strategy's final 07–13 cycle completes.
# Cron: 5 14 * * 1-5 /bin/bash ${WORKSPACE}/scripts/trading_close.sh >> /opt/data/agentic-os-root/system/logs/trading_close.log 2>&1
set -euo pipefail

TRADING_DIR="${WORKSPACE}/trading"
ENV_FILE="${TRADING_DIR}/.env"
DATA_DIR="/opt/data/agentic-os-root/data/trading"
LOG_TAG="[trading_close]"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
ALPACA_CLI="/usr/local/bin/alpaca"
ALPACA_CLI_REQUIRED="0.0.12"  # pin — update only after manual testing

echo "$LOG_TAG End-of-day close for $TODAY at $(TZ=America/Edmonton date)"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "$LOG_TAG ERROR: trading .env not found at $ENV_FILE" >&2
  exit 1
fi

if [[ ! -x "$ALPACA_CLI" ]]; then
  echo "$LOG_TAG ERROR: alpaca CLI not found at $ALPACA_CLI" >&2
  exit 1
fi
ALPACA_CLI_VERSION=$("$ALPACA_CLI" version 2>/dev/null || echo "unknown")
if [[ "$ALPACA_CLI_VERSION" != "$ALPACA_CLI_REQUIRED" ]]; then
  echo "$LOG_TAG ERROR: alpaca CLI version mismatch — got $ALPACA_CLI_VERSION, need $ALPACA_CLI_REQUIRED. Test before updating ALPACA_CLI_REQUIRED." >&2
  exit 1
fi

source "$ENV_FILE"

# ── Performance snapshot ──────────────────────────────────────────────────────
echo "$LOG_TAG Running performance report..."
/usr/bin/python3 "$TRADING_DIR/risk/performance.py" 2>&1 || {
  echo "$LOG_TAG WARN: performance.py exited with error — continuing"
}

# ── Position + equity summary ─────────────────────────────────────────────────
SUMMARY=$(/usr/bin/python3 - <<'PYEOF'
import os, requests, json

key    = os.environ.get('APCA_API_KEY_ID', '')
secret = os.environ.get('APCA_API_SECRET_KEY', '')
base   = 'https://paper-api.alpaca.markets'
hdr    = {'APCA-API-KEY-ID': key, 'APCA-API-SECRET-KEY': secret}

try:
    def api_get(path):
        r = requests.get(f"{base}{path}", headers=hdr, timeout=10)
        if r.status_code == 401:
            raise RuntimeError("Alpaca 401 Unauthorized — API keys invalid or expired. Regenerate at alpaca.markets.")
        if r.status_code != 200:
            raise RuntimeError(f"Alpaca {r.status_code}: {r.text[:200]}")
        return r.json()

    acct      = api_get("/v2/account")
    positions = api_get("/v2/positions")
    orders    = api_get("/v2/orders?status=open")

    equity   = float(acct.get('equity', 0))
    last_eq  = float(acct.get('last_equity', equity))
    day_pnl  = equity - last_eq
    sign     = '+' if day_pnl >= 0 else ''

    pos_count    = len(positions) if isinstance(positions, list) else 0
    ord_count    = len(orders) if isinstance(orders, list) else 0
    total_unreal = sum(float(p.get('unrealized_pl', 0)) for p in (positions if isinstance(positions, list) else []))

    print(f"Equity: ${equity:,.2f}  ({sign}${day_pnl:.2f} today)")
    print(f"Open positions: {pos_count}  |  Open orders: {ord_count}")
    print(f"Total unrealized P&L: ${total_unreal:+.2f}")
except Exception as e:
    print(f"(Alpaca unavailable: {e})")
PYEOF
)

echo "$LOG_TAG $SUMMARY"

# ── Write daily snapshot to data dir ─────────────────────────────────────────
SNAPSHOT_FILE="$DATA_DIR/eod_snapshot_${TODAY}.txt"
mkdir -p "$DATA_DIR"
{
  echo "EOD Snapshot — $TODAY"
  echo "Generated: $(TZ=America/Edmonton date)"
  echo ""
  echo "$SUMMARY"
} > "$SNAPSHOT_FILE"

echo "$LOG_TAG Snapshot written: $SNAPSHOT_FILE"
echo "$LOG_TAG Done"
