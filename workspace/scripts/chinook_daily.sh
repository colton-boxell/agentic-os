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
  # New content means a new /daily/<date>/ URL is about to be queued for
  # social posting — deploy now so that URL is live before anyone clicks it.
  # (Previously a separate hand-run step; found dead-linking live posts on
  # 2026-08-26 because it was never wired in.)
  "$OS_ROOT/workspace/scripts/chinook_deploy.sh"
  emit_event exec ok "step=chinook_deploy"
fi
