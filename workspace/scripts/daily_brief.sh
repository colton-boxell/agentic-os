#!/usr/bin/env bash
# Daily brief: Chinook revenue-path status + full job/infra health → Telegram.
# Deterministic — no LLM call. Replaces the former daily_brief/pipeline_status/
# system_health_report trio (all three sent separately and had gone stale).
# Usage:    ./daily_brief.sh
# Testing:  DATE_OVERRIDE=2026-06-15 DRY_RUN=1 ./daily_brief.sh
set -euo pipefail

export HERMES_HOME="/opt/data"                        # cron doesn't inherit this
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
RS_ROOT="${WORKSPACE}/research_synthesis"
LOG_TAG="[daily_brief]"

source "${OS_ROOT}/system/scripts/lib/common.sh"

TARGET_DATE="${DATE_OVERRIDE:-$(TZ=America/Edmonton date +%Y-%m-%d)}"

"${OS_ROOT}/system/scripts/preflight.sh" daily_brief || exit 1

echo "$LOG_TAG Running for $TARGET_DATE"

MESSAGE=$(python3 "${OS_ROOT}/system/scripts/brief_body.py" --date "$TARGET_DATE")
echo "$LOG_TAG Message generated (${#MESSAGE} chars)"

HEALTH_DIR="${OS_ROOT}/data/system/health_report"
mkdir -p "$HEALTH_DIR"
echo "$MESSAGE" > "${HEALTH_DIR}/nightly_${TARGET_DATE}.md.tmp" && mv "${HEALTH_DIR}/nightly_${TARGET_DATE}.md.tmp" "${HEALTH_DIR}/nightly_${TARGET_DATE}.md"

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  echo "$LOG_TAG DRY_RUN=1 — skipping Telegram send"
  echo "$MESSAGE"
  exit 0
fi

if telegram_send "$MESSAGE"; then
  mkdir -p "${OS_ROOT}/data/system/daily_brief"
  TZ=America/Edmonton date +%Y-%m-%dT%H:%M:%S > "${OS_ROOT}/data/system/daily_brief/.last_success"
  mkdir -p "$(dirname "${OS_ROOT}/memory/agents/executive.chief_of_staff.learnings.md")"
  echo "$(TZ=America/Edmonton date +%Y-%m-%d) — run completed successfully" >> "${OS_ROOT}/memory/agents/executive.chief_of_staff.learnings.md"
  echo "$LOG_TAG Sent to Telegram OK"
else
  echo "$LOG_TAG ERROR: Telegram send failed" >&2
  exit 1
fi

# ── Chinook Brief LinkedIn post (queued by chinook_daily.py, needs approval) ─
# Sent as raw, un-summarized follow-up messages — a ~5000-char article and
# post body would not survive an LLM rewrite intact, and there is none here
# to survive anyway. Telegram caps a message at 4096 chars, so a long
# article routinely needs to be split into multiple chunks.
CHINOOK_QUEUE_FILE="${RS_ROOT}/marketing/social_media/queue/${TARGET_DATE}.json"
CHINOOK_RAW_MESSAGES=()
if [[ -f "$CHINOOK_QUEUE_FILE" && ! -f "${CHINOOK_QUEUE_FILE%.json}.posted" ]]; then
  CHINOOK_LINKEDIN=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['linkedin'])" "$CHINOOK_QUEUE_FILE" 2>/dev/null || true)
  if [[ -n "$CHINOOK_LINKEDIN" ]]; then
    CHINOOK_SITE_FILE="${WORKSPACE}/chinook_site/src/content/daily/${TARGET_DATE}.md"
    CHINOOK_TITLE=""
    CHINOOK_ARTICLE=""
    if [[ -f "$CHINOOK_SITE_FILE" ]]; then
      CHINOOK_TITLE=$(sed -n 's/^title: *"\(.*\)"$/\1/p' "$CHINOOK_SITE_FILE" | head -1)
      CHINOOK_ARTICLE=$(awk '/^---$/{c++; next} c>=2' "$CHINOOK_SITE_FILE")
    fi
    CHINOOK_RAW_MESSAGES+=("Site article — ${CHINOOK_TITLE:-untitled} (not live until you approve)

${CHINOOK_ARTICLE}")
    CHINOOK_RAW_MESSAGES+=("Social post text:

${CHINOOK_LINKEDIN}

To approve and post: reply \"approve chinook\" here on Telegram.")
  fi
fi

if [[ "${DRY_RUN:-0}" != "1" ]]; then
  CHINOOK_CHUNK_DIR=$(mktemp -d -t daily_brief_chinook_chunks.XXXXXX)
  for i in "${!CHINOOK_RAW_MESSAGES[@]}"; do
    python3 -c "
import sys
text = sys.stdin.read()
limit = 4000

def split_by_limit(s, limit):
    if len(s) <= limit:
        return [s]
    # try blank-line paragraphs first, then single newlines, then hard slice
    for sep in ('\n\n', '\n'):
        parts = s.split(sep)
        if len(parts) > 1:
            chunks, cur = [], ''
            for p in parts:
                cand = (cur + sep + p) if cur else p
                if len(cand) > limit and cur:
                    chunks.extend(split_by_limit(cur, limit))
                    cur = p
                else:
                    cur = cand
            if cur:
                chunks.extend(split_by_limit(cur, limit))
            return chunks
    return [s[i:i + limit] for i in range(0, len(s), limit)]

chunks = split_by_limit(text, limit)
for n, c in enumerate(chunks):
    open(f'{sys.argv[1]}/{n:03d}', 'w').write(c)
" "$CHINOOK_CHUNK_DIR" <<< "${CHINOOK_RAW_MESSAGES[$i]}"

    ALL_OK=1
    CHUNK_COUNT=0
    for chunk_file in "$CHINOOK_CHUNK_DIR"/*; do
      CHUNK_COUNT=$((CHUNK_COUNT + 1))
      if ! telegram_send "$(cat "$chunk_file")"; then
        ALL_OK=0
        echo "$LOG_TAG ERROR: Chinook follow-up $((i+1)) chunk failed" >&2
      fi
    done
    rm -f "$CHINOOK_CHUNK_DIR"/*
    [[ "$ALL_OK" == "1" ]] && echo "$LOG_TAG Chinook follow-up $((i+1))/${#CHINOOK_RAW_MESSAGES[@]} sent to Telegram OK (${CHUNK_COUNT} part(s))"
  done
  rmdir "$CHINOOK_CHUNK_DIR" 2>/dev/null || true
fi
