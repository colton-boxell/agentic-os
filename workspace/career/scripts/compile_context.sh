#!/usr/bin/env bash
# compile_context.sh — Pre-merge slow-changing static files for career agent scripts.
# Priya (career_market_search.sh) and Jordan (jordan_market_review.sh) each read
# a single compiled context file instead of 3–4 files on every run.
# MEMORY.md files are intentionally excluded — agents update them regularly, so
# they must always be read fresh at runtime.
#
# Cron: 0 6 * * * /opt/data/agentic-os-root/workspace/career/scripts/compile_context.sh >> /opt/data/agentic-os-root/system/logs/compile_context.log 2>&1
#
# Safe to run repeatedly (idempotent — overwrites output files in place).

set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

CAREER_DIR="$WORKSPACE/career"
MARKET_DIR="$CAREER_DIR/market"
STRATEGY_DIR="$CAREER_DIR/strategy"
TIMESTAMP=$(TZ=America/Edmonton date '+%Y-%m-%d %H:%M')

# ── Priya compiled context: SOUL.md + career_goals.md ────────────────────────
PRIYA_OUT="$MARKET_DIR/priya_compiled_context.md"
{
  echo "## Compiled: $TIMESTAMP"
  echo ""
  echo "--- PRIYA'S SOUL (operating principles) ---"
  cat "$MARKET_DIR/SOUL.md"
  echo ""
  echo "--- COLTON'S CAREER GOALS ---"
  cat "$CAREER_DIR/career_goals.md"
} > "$PRIYA_OUT"
echo "[compile_context] Written: $PRIYA_OUT ($(wc -c < "$PRIYA_OUT") bytes)"

# ── Jordan compiled context: SOUL.md + career_goals.md ───────────────────────
JORDAN_OUT="$STRATEGY_DIR/jordan_compiled_context.md"
{
  echo "## Compiled: $TIMESTAMP"
  echo ""
  echo "--- JORDAN'S SOUL (operating principles) ---"
  cat "$STRATEGY_DIR/SOUL.md"
  echo ""
  echo "--- COLTON'S CAREER GOALS ---"
  cat "$CAREER_DIR/career_goals.md"
} > "$JORDAN_OUT"
echo "[compile_context] Written: $JORDAN_OUT ($(wc -c < "$JORDAN_OUT") bytes)"

echo "[compile_context] Done — $TIMESTAMP"
