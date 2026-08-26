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
# Deploy is gated behind Telegram approval (chinook_publish.sh, triggered by
# the chinook_approved Vera rule) — not run here. See the distribution plan's
# Session 6 spec: site + social go live together, after a human approves.
