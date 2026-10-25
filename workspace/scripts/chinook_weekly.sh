#!/usr/bin/env bash
# chinook_weekly.sh — Session 9: synthesizes the week's daily posts into one
# longform article, gated on content_gates.json's weekly_unlocked (Session 11).
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "chinook_weekly"

out=$(python3 "$OS_ROOT/workspace/scripts/chinook_weekly.py")
echo "$out"

if [[ "$out" == *"skipping"* ]]; then
  emit_event write skip "step=chinook_weekly"
else
  emit_event write ok "step=chinook_weekly"
fi
# Deploy + Postiz scheduling stay gated behind Telegram approval, same as
# daily — chinook_publish.sh / the chinook_approved Vera rule are content-type
# agnostic, so no changes needed there for weekly to flow through it.
