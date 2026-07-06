#!/usr/bin/env bash
# preflight.sh — Pre-flight checks for scheduled agentic OS jobs.
#
# Usage: source or call before any cron script to gate on system health.
#   preflight.sh <job_id> [required_data_file]
#
# Exit codes:
#   0 — all checks passed, proceed
#   1 — check failed, abort job and log reason
#
# Examples:
#   /opt/data/agentic-os-root/system/scripts/preflight.sh daily_brief
#   /opt/data/agentic-os-root/system/scripts/preflight.sh career_market_search

set -euo pipefail

JOB_ID="${1:-unknown}"
OS_ROOT="${OS_ROOT:-${HERMES_HOME:-/opt/data}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
LOGS_DIR="$OS_ROOT/system/logs"
VECTORS_DB="$OS_ROOT/memory/vectors/index.db"
LOG_TAG="[preflight:$JOB_ID]"

fail() {
  echo "$LOG_TAG ABORT: $1" >&2
  exit 1
}

pass() {
  echo "$LOG_TAG OK: $1"
}

echo "$LOG_TAG Running pre-flight checks for $JOB_ID at $(TZ=America/Edmonton date)"

# ── 1. Vector index freshness (warn if > 7 days old) ─────────────────────────
if [[ -f "$VECTORS_DB" ]]; then
  AGE_DAYS=$(( ( $(date +%s) - $(date -r "$VECTORS_DB" +%s) ) / 86400 ))
  if [[ $AGE_DAYS -gt 7 ]]; then
    echo "$LOG_TAG WARN: Vector index is ${AGE_DAYS} days old — consider running ingest_vectors.py"
  else
    pass "Vector index is ${AGE_DAYS} days old"
  fi
else
  echo "$LOG_TAG WARN: Vector index not found at $VECTORS_DB"
fi

# ── 2. Job-specific precondition checks ──────────────────────────────────────
case "$JOB_ID" in

  daily_brief)
    # Requires: career data exists (yesterday's or fallback)
    YESTERDAY=$(TZ=America/Edmonton date -d "yesterday" +%Y-%m-%d)
    CAREER_DIR="$OS_ROOT/data/career"
    if [[ -f "$CAREER_DIR/top_roles_${YESTERDAY}.md" ]]; then
      pass "Career data for $YESTERDAY found"
    elif [[ -f "$CAREER_DIR/top_roles_today.md" ]]; then
      echo "$LOG_TAG WARN: No dated career file for $YESTERDAY — will use top_roles_today.md fallback"
    else
      echo "$LOG_TAG WARN: No career data found — career section will be omitted"
    fi
    # Requires: meal plan exists for this week
    YEAR=$(TZ=America/Edmonton date +%Y)
    WEEK=$(TZ=America/Edmonton date +%V)
    MEAL_FILE="$WORKSPACE/grocery_planning/weekly/week_${YEAR}_W${WEEK}.md"
    if [[ -f "$MEAL_FILE" ]]; then
      pass "Meal plan for W$WEEK found"
    else
      echo "$LOG_TAG WARN: No meal plan for $YEAR-W$WEEK — meal section will be empty"
    fi
    ;;

  career_market_search)
    # Requires: hermes is reachable
    HERMES_BIN="/opt/hermes/.venv/bin/hermes"
    if [[ ! -x "$HERMES_BIN" ]]; then
      fail "Hermes binary not found at $HERMES_BIN"
    fi
    if [[ -z "$(grep -m1 OPENROUTER_API_KEY /opt/data/.env | cut -d= -f2 | tr -d '[:space:]')" ]]; then
      fail "OPENROUTER_API_KEY not set in /opt/data/.env"
    fi
    pass "Hermes and API key available"
    ;;

  trading_close)
    # Requires: trading state files exist
    TRADING_DATA="$OS_ROOT/data/trading"
    if [[ ! -f "$TRADING_DATA/portfolio_state.json" ]]; then
      echo "$LOG_TAG WARN: portfolio_state.json not found — trading may not have run today"
    else
      pass "Trading state files present"
    fi
    ;;

  ingest_vectors)
    # Always safe to run — just verify source files exist
    SOUL_COUNT=$(find $WORKSPACE -name "SOUL.md" 2>/dev/null | wc -l)
    pass "Found $SOUL_COUNT SOUL.md files to ingest"
    ;;

  *)
    pass "No specific preconditions for $JOB_ID"
    ;;
esac

# ── 3. Disk space check (warn if < 500MB free) ───────────────────────────────
FREE_MB=$(df /opt/data --output=avail -BM | tail -1 | tr -d 'M ')
if [[ $FREE_MB -lt 500 ]]; then
  echo "$LOG_TAG WARN: Only ${FREE_MB}MB free on /opt/data"
else
  pass "Disk space OK (${FREE_MB}MB free)"
fi

echo "$LOG_TAG Pre-flight complete — proceeding"
exit 0
