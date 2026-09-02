#!/usr/bin/env bash
# chinook_post.sh — Session 6 of the Chinook Brief distribution plan.
# Posts today's (or a given date's) LinkedIn + Bluesky bodies from
# marketing/social_media/queue/<date>.json to Postiz, but only after a human
# has approved it — mirrors the *_APPROVED touch-file convention used by
# product_watchdog.sh. No cron: run manually after reviewing the queued post.
#
# Usage:   chinook_post.sh [YYYY-MM-DD] [daily|weekly]
# Approve: touch marketing/social_media/queue/<date>.approved         (daily)
#          touch marketing/social_media/queue/weekly-<date>.approved  (weekly, Session 9)
# Requires: POSTIZ_API_KEY exported (Postiz UI → Settings → API Keys)
#
# X is queued in the same JSON but not posted — X's developer API has no free
# tier anymore (confirmed 2026-08-26, test post hit 402 "credits depleted").
# Revisit once the site has enough traffic to justify the paid tier.
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
QUEUE_DIR="${WORKSPACE}/research_synthesis/marketing/social_media/queue"
LINKEDIN_INTEGRATION_ID="cmt3sjjmh0001r1p2h1c8amh3"
BLUESKY_INTEGRATION_ID="cmt9hwxyl0005r1p2wvalwr0l"
LOG_TAG="[chinook_post]"

if [[ -f /opt/data/.env ]]; then
  [[ -z "${POSTIZ_API_KEY:-}" ]] && export POSTIZ_API_KEY="$(grep -m1 '^POSTIZ_API_KEY=' /opt/data/.env | cut -d= -f2-)"
  [[ -z "${POSTIZ_API_URL:-}" ]] && export POSTIZ_API_URL="$(grep -m1 '^POSTIZ_API_URL=' /opt/data/.env | cut -d= -f2-)"
fi

DATE="${1:-$(TZ=America/Edmonton date +%Y-%m-%d)}"
TYPE="${2:-daily}"
PREFIX=""
[[ "$TYPE" == "weekly" ]] && PREFIX="weekly-"
QUEUE_FILE="$QUEUE_DIR/${PREFIX}${DATE}.json"
APPROVED_FILE="$QUEUE_DIR/${PREFIX}${DATE}.approved"
POSTED_FILE="$QUEUE_DIR/${PREFIX}${DATE}.posted"
# Per-platform markers: chinook_publish.sh -> chinook_post.sh is retried
# on every throttled Vera pass until it exits 0 (approval flag only clears
# on success). Without these, a partial failure (e.g. LinkedIn posts fine,
# Bluesky's API call then fails) would re-post to LinkedIn on every retry
# until Bluesky also succeeds — a real double-post, not a hypothetical one.
POSTED_LINKEDIN="$QUEUE_DIR/${PREFIX}${DATE}.posted.linkedin"
POSTED_BLUESKY="$QUEUE_DIR/${PREFIX}${DATE}.posted.bluesky"

[[ -f "$QUEUE_FILE" ]] || { echo "$LOG_TAG no $TYPE queue file for $DATE ($QUEUE_FILE) — nothing to do"; exit 0; }
[[ -f "$POSTED_FILE" ]] && { echo "$LOG_TAG $TYPE $DATE already posted — skipping"; exit 0; }
[[ -f "$APPROVED_FILE" ]] || { echo "$LOG_TAG $TYPE $DATE not approved yet — touch $APPROVED_FILE to approve"; exit 0; }
[[ -n "${POSTIZ_API_KEY:-}" ]] || { echo "$LOG_TAG POSTIZ_API_KEY not set — get one from Postiz Settings > API Keys" >&2; exit 1; }

SCHEDULE=$(date -u -d "+1 minute" +%Y-%m-%dT%H:%M:%SZ)

if [[ -f "$POSTED_LINKEDIN" ]]; then
  echo "$LOG_TAG $TYPE $DATE already posted to LinkedIn — skipping"
else
  LINKEDIN_CONTENT=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['linkedin'])" "$QUEUE_FILE")
  echo "$LOG_TAG posting $TYPE $DATE to LinkedIn ($LINKEDIN_INTEGRATION_ID)"
  postiz posts:create -c "$LINKEDIN_CONTENT" -s "$SCHEDULE" -i "$LINKEDIN_INTEGRATION_ID"
  date -Is > "$POSTED_LINKEDIN"
fi

if [[ -f "$POSTED_BLUESKY" ]]; then
  echo "$LOG_TAG $TYPE $DATE already posted to Bluesky — skipping"
else
  BLUESKY_CONTENT=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['bluesky'])" "$QUEUE_FILE")
  echo "$LOG_TAG posting $TYPE $DATE to Bluesky ($BLUESKY_INTEGRATION_ID)"
  postiz posts:create -c "$BLUESKY_CONTENT" -s "$SCHEDULE" -i "$BLUESKY_INTEGRATION_ID"
  date -Is > "$POSTED_BLUESKY"
fi

date -Is > "$POSTED_FILE"
echo "$LOG_TAG posted and stamped $POSTED_FILE"
