#!/usr/bin/env bash
# chinook_monthly.sh — Session 10: gathers the past month's weekly longforms
# and drops a claude -p trigger for telegram_daemon.py's BuildManager, gated
# on content_gates.json's monthly_unlocked (Session 11).
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "chinook_monthly"

out=$(python3 "$OS_ROOT/workspace/scripts/chinook_monthly.py")
echo "$out"

if [[ "$out" == *"skipping"* ]]; then
  emit_event write skip "step=chinook_monthly"
else
  emit_event write ok "step=chinook_monthly"
fi
# The actual claude -p / ars-full run, PDF render, site abstract, and Payhip
# draft all happen inside telegram_daemon.py once it picks up the trigger
# flag this writes — see chinook_monthly.py's module docstring for why.
