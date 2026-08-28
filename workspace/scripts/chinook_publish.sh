#!/usr/bin/env bash
# chinook_publish.sh — Session 6 final step of the Chinook Brief distribution
# plan. Triggered by Vera (rules.yaml: chinook_approved) when Telegram
# approval lands (telegram_daemon.py: chinook_approve() writes both the
# queue/<date>.approved marker and the data/vera/chinook_approval_flag
# wake-flag this rule watches). Deploys the site, then posts to social, then
# clears the wake-flag.
#
# The flag must be deleted here: Vera's flag_newer_than_state trigger never
# advances its own state_key for trigger_script actions (checked in
# orchestrator.py — only hermes_workflow actions do that themselves), so
# without deleting the flag this would refire every Vera pass forever.
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "chinook_publish"

"$OS_ROOT/workspace/scripts/chinook_deploy.sh"
emit_event exec ok "step=chinook_deploy"

"$OS_ROOT/workspace/scripts/chinook_post.sh" "" daily
emit_event write ok "step=chinook_post"

# Session 9: weekly is a second, independent approve — chinook_post.sh no-ops
# cleanly when there's no queued/approved weekly-<date> entry, so this is
# always safe to call even on days nothing weekly was approved.
"$OS_ROOT/workspace/scripts/chinook_post.sh" "" weekly
emit_event write ok "step=chinook_post_weekly"

rm -f "$OS_ROOT/data/vera/chinook_approval_flag"
