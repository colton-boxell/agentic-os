#!/usr/bin/env bash
# chinook_post.sh — Session 6 of the Chinook Brief distribution plan.
# Posts today's (or a given date's) LinkedIn body from
# marketing/social_media/queue/<date>.json to Postiz, but only after a human
# has approved it — mirrors the *_APPROVED touch-file convention used by
# product_watchdog.sh. No cron: run manually after reviewing the queued post.
#
# Usage:   chinook_post.sh [YYYY-MM-DD]
# Approve: touch marketing/social_media/queue/<date>.approved
# Requires: POSTIZ_API_KEY exported (Postiz UI → Settings → API Keys)
#
# X/Bluesky are queued in the same JSON but have no Postiz integration yet
# (LinkedIn-only until those accounts are connected) — see the plan's resume
# notes in commit d5413a0.
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
QUEUE_DIR="${WORKSPACE}/research_synthesis/marketing/social_media/queue"
LINKEDIN_INTEGRATION_ID="cmt3sjjmh0001r1p2h1c8amh3"
LOG_TAG="[chinook_post]"

DATE="${1:-$(TZ=America/Edmonton date +%Y-%m-%d)}"
QUEUE_FILE="$QUEUE_DIR/${DATE}.json"
APPROVED_FILE="$QUEUE_DIR/${DATE}.approved"
POSTED_FILE="$QUEUE_DIR/${DATE}.posted"

[[ -f "$QUEUE_FILE" ]] || { echo "$LOG_TAG no queue file for $DATE ($QUEUE_FILE) — nothing to do"; exit 0; }
[[ -f "$POSTED_FILE" ]] && { echo "$LOG_TAG $DATE already posted — skipping"; exit 0; }
[[ -f "$APPROVED_FILE" ]] || { echo "$LOG_TAG $DATE not approved yet — touch $APPROVED_FILE to approve"; exit 0; }
[[ -n "${POSTIZ_API_KEY:-}" ]] || { echo "$LOG_TAG POSTIZ_API_KEY not set — get one from Postiz Settings > API Keys" >&2; exit 1; }

CONTENT=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['linkedin'])" "$QUEUE_FILE")

echo "$LOG_TAG posting $DATE to LinkedIn ($LINKEDIN_INTEGRATION_ID)"
postiz posts:create -c "$CONTENT" -i "$LINKEDIN_INTEGRATION_ID"

date -Is > "$POSTED_FILE"
echo "$LOG_TAG posted and stamped $POSTED_FILE"
