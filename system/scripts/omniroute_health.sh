#!/usr/bin/env bash
# omniroute_health.sh — Quick OmniRoute status check.
#
# Usage: bash system/scripts/omniroute_health.sh
# Exit 0 = healthy; exit 1 = daemon down or no active providers.

set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
OMNIROUTE_DATA_DIR="${OMNIROUTE_DATA_DIR:-/opt/data/.omniroute}"
OMNIROUTE_PORT="${OMNIROUTE_PORT:-20128}"
OMNIROUTE_LOG="${OMNIROUTE_LOG:-$OS_ROOT/system/logs/omniroute.log}"

_ok()   { echo "  ✓ $*"; }
_warn() { echo "  ⚠ $*"; }
_err()  { echo "  ✗ $*" >&2; }

echo "=== OmniRoute health: $(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Daemon PID
PID_FILE="$OMNIROUTE_DATA_DIR/server/.pid"
if [[ -f "$PID_FILE" ]]; then
  PID=$(cat "$PID_FILE" 2>/dev/null || true)
  if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
    _ok "daemon running (PID $PID)"
  else
    _err "PID file exists but process $PID is gone — run omniroute_setup.sh"
    exit 1
  fi
else
  _err "no PID file at $PID_FILE — OmniRoute not started — run omniroute_setup.sh"
  exit 1
fi

# Health endpoint
HEALTH=$(curl -s --max-time 5 "http://127.0.0.1:$OMNIROUTE_PORT/api/monitoring/health" 2>/dev/null)
if echo "$HEALTH" | grep -q '"status":"healthy"'; then
  UPTIME=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(round(d.get('uptime',0)/3600,1))" 2>/dev/null || echo '?')
  ACTIVE=$(echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('providerSummary',{}).get('activeCount','?'))" 2>/dev/null || echo '?')
  _ok "healthy — uptime ${UPTIME}h, ${ACTIVE} active providers"
else
  _err "health check failed: $(echo "$HEALTH" | head -c 200)"
  exit 1
fi

# Provider list
echo ""
echo "--- Providers ---"
DATA_DIR="$OMNIROUTE_DATA_DIR" omniroute providers list 2>/dev/null | grep -v '^\[' || true

# Provider key health
echo ""
echo "--- Key status ---"
DATA_DIR="$OMNIROUTE_DATA_DIR" omniroute providers status 2>/dev/null | grep -v '^\[' || true

# Recent log tail (last 10 lines)
echo ""
echo "--- Log tail (last 10 lines) ---"
if [[ -f "$OMNIROUTE_LOG" ]]; then
  tail -10 "$OMNIROUTE_LOG"
else
  _warn "no log file at $OMNIROUTE_LOG"
fi

echo ""
echo "=== Done"
