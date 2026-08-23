#!/usr/bin/env bash
# chinook_daily.sh — Session 4: cuts today's Orion digest into one Chinook
# Brief daily post. See docs/superpowers/plans/... Chinook distribution plan.
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "chinook_daily"

out=$(python3 "$OS_ROOT/workspace/scripts/chinook_daily.py")
echo "$out"

if [[ "$out" == *"skipping"* ]]; then
  emit_event write skip "step=chinook_daily"
else
  emit_event write ok "step=chinook_daily"
fi
