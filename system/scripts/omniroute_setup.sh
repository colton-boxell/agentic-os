#!/usr/bin/env bash
# omniroute_setup.sh — Idempotent OmniRoute bootstrap for the Hermes container.
#
# Safe to re-run any time (after container restart, key rotation, or fresh clone).
# Does NOT call LLM inference — all operations are deterministic shell/Node.js.
#
# What it does:
#   1. Starts OmniRoute if not already running
#   2. Syncs provider API keys from /opt/data/.env → OmniRoute DB (encrypted),
#      auto-creating connections for new providers (e.g. google, mistral)
#   3. Fetches each provider's live model catalog, test-calls free
#      large-context candidates, and rebuilds every combo's model list from
#      whichever ones actually respond (priority strategy, Cerebras last)
#   4. Adds the @reboot cron entry if missing
#   5. Tests every configured provider and prints a status table
#
# Usage:
#   bash system/scripts/omniroute_setup.sh [--skip-cron] [--skip-smoke]
#
# Requirements:
#   - OmniRoute installed globally:  npm install -g omniroute@latest  (as root, Node ≥22)
#   - Providers added via dashboard at least once (setup creates the rows; this script updates keys)
#   - /opt/data/.omniroute/.env contains STORAGE_ENCRYPTION_KEY
#   - /opt/data/.env contains provider keys (OPENROUTER_API_KEY, NVIDIA_API_KEY, etc.)

set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
OMNIROUTE_DATA_DIR="${OMNIROUTE_DATA_DIR:-/opt/data/.omniroute}"
OMNIROUTE_PORT="${OMNIROUTE_PORT:-20128}"
OMNIROUTE_LOG="${OMNIROUTE_LOG:-$OS_ROOT/system/logs/omniroute.log}"
DB_JS="$OS_ROOT/system/scripts/lib/omniroute_db.js"

SKIP_CRON=false
SKIP_SMOKE=false
for arg in "$@"; do
  [[ "$arg" == "--skip-cron"  ]] && SKIP_CRON=true
  [[ "$arg" == "--skip-smoke" ]] && SKIP_SMOKE=true
done

_log() { echo "[omniroute_setup] $(date -u +%H:%M:%SZ) $*"; }
_ok()  { echo "  ✓ $*"; }
_err() { echo "  ✗ $*" >&2; }

# --------------------------------------------------------------------------
# 1. OmniRoute daemon
# --------------------------------------------------------------------------
_log "=== 1. OmniRoute daemon"

OMNIROUTE_BIN="$(command -v omniroute 2>/dev/null || echo '')"
if [[ -z "$OMNIROUTE_BIN" ]]; then
  _err "omniroute not found on PATH. Install: npm install -g omniroute@latest (Node >=22)"
  exit 1
fi

PID_FILE="$OMNIROUTE_DATA_DIR/server/.pid"
RUNNING=false
if [[ -f "$PID_FILE" ]]; then
  PID=$(cat "$PID_FILE" 2>/dev/null || true)
  if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
    _ok "already running (PID $PID)"
    RUNNING=true
  fi
fi

if [[ "$RUNNING" == false ]]; then
  _log "Starting OmniRoute..."
  mkdir -p "$(dirname "$OMNIROUTE_LOG")"
  DATA_DIR="$OMNIROUTE_DATA_DIR" PORT="$OMNIROUTE_PORT" REQUIRE_API_KEY=false \
    omniroute >> "$OMNIROUTE_LOG" 2>&1 &
  DAEMON_PID=$!
  _log "Waiting for health endpoint..."
  for i in $(seq 1 30); do
    if curl -s --max-time 2 "http://127.0.0.1:$OMNIROUTE_PORT/api/monitoring/health" 2>/dev/null | grep -q '"status":"healthy"'; then
      _ok "started (PID $DAEMON_PID, port $OMNIROUTE_PORT)"
      break
    fi
    [[ $i -eq 30 ]] && { _err "OmniRoute failed to start in 30s — check $OMNIROUTE_LOG"; exit 1; }
    sleep 1
  done
fi

# Quick health check
HEALTH=$(curl -s --max-time 5 "http://127.0.0.1:$OMNIROUTE_PORT/api/monitoring/health" 2>/dev/null)
echo "$HEALTH" | grep -q '"status":"healthy"' && _ok "health endpoint OK" || { _err "health check failed"; exit 1; }

# --------------------------------------------------------------------------
# 2. Sync provider keys from /opt/data/.env → OmniRoute DB
# --------------------------------------------------------------------------
_log "=== 2. Sync provider keys"

# Extract provider keys from .env and pass directly to Node (avoids sourcing issues)
# GOOGLE_API_KEY / MISTRAL_API_KEY are optional — add them to /opt/data/.env
# (free tiers: aistudio.google.com, console.mistral.ai) to bring those
# providers into the failover chain. sync-keys auto-creates the DB
# connection row the first time a key shows up.
_extract_key() { grep -m1 "^${1}=" /opt/data/.env 2>/dev/null | cut -d= -f2-; }
OPENROUTER_API_KEY="$(_extract_key OPENROUTER_API_KEY)" \
NVIDIA_API_KEY="$(_extract_key NVIDIA_API_KEY)" \
CEREBRAS_API_KEY="$(_extract_key CEREBRAS_API_KEY)" \
GROQ_API_KEY="$(_extract_key GROQ_API_KEY)" \
GOOGLE_API_KEY="$(_extract_key GOOGLE_API_KEY)" \
MISTRAL_API_KEY="$(_extract_key MISTRAL_API_KEY)" \
  node "$DB_JS" sync-keys

# --------------------------------------------------------------------------
# 3. Combo strategy: fetch each provider's live model catalog, rank free
#    large-context models, test-call candidates, rebuild every combo from
#    whichever ones actually respond (falls back to the static
#    DEAD_MODELS/GOOD_MODEL rules per-provider if a catalog fetch fails).
# --------------------------------------------------------------------------
_log "=== 3. Combo strategy (model discovery)"

DATA_DIR="$OMNIROUTE_DATA_DIR" node "$DB_JS" optimize-models

# Hermes CLI caches each combo's context window locally and never re-checks
# it — if a combo previously bottomed out at a low-context model (e.g. one
# DEAD_MODELS just pruned), that low number stays cached and hard-blocks
# every future call even after the combo is fixed. Clear it so Hermes
# re-queries the live (post-fix) value on next call.
CONTEXT_CACHE="$OS_ROOT/system/hermes_lite_home/context_length_cache.yaml"
if [[ -f "$CONTEXT_CACHE" ]]; then
  rm -f "$CONTEXT_CACHE"
  _ok "cleared stale context_length_cache.yaml"
fi

# --------------------------------------------------------------------------
# 4. @reboot cron entry
# --------------------------------------------------------------------------
_log "=== 4. Cron persistence"

CRON_LINE="@reboot sleep 10 && DATA_DIR=$OMNIROUTE_DATA_DIR PORT=$OMNIROUTE_PORT REQUIRE_API_KEY=false omniroute >> $OMNIROUTE_LOG 2>&1"

if $SKIP_CRON; then
  _log "  (--skip-cron: skipped)"
elif crontab -l 2>/dev/null | grep -q "omniroute.*$OMNIROUTE_PORT"; then
  _ok "cron @reboot entry already present"
else
  (crontab -l 2>/dev/null; echo "$CRON_LINE") | crontab -
  _ok "cron @reboot entry added"
fi

# --------------------------------------------------------------------------
# 5. Provider test table
# --------------------------------------------------------------------------
_log "=== 5. Provider tests"

DATA_DIR="$OMNIROUTE_DATA_DIR" omniroute providers list 2>/dev/null | grep -v '^\[' || true

echo ""
_log "Testing each provider (may take 10-30s)..."
# test-all exits non-zero if any provider fails — that's expected when keys are exhausted
DATA_DIR="$OMNIROUTE_DATA_DIR" omniroute providers test-all 2>/dev/null || true

# --------------------------------------------------------------------------
# 6. Optional smoke test (calls Hermes → inference)
# --------------------------------------------------------------------------
if $SKIP_SMOKE; then
  _log "=== Smoke test skipped (--skip-smoke)"
else
  _log "=== 6. Smoke test (hermes_lite.py)"
  SMOKE_OUT=$(python3 "$OS_ROOT/system/scripts/hermes_lite.py" -q "Reply with the single word: ok" 2>/dev/null)
  if [[ "$SMOKE_OUT" == *ok* ]]; then
    _ok "smoke test passed: '$SMOKE_OUT'"
  else
    _err "smoke test unexpected output: '$SMOKE_OUT'"
    exit 1
  fi
fi

_log "=== Setup complete"
