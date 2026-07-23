#!/usr/bin/env bash
# pipeline_status.sh — Nightly health check for all agentic OS cron jobs.
# Checks each expected job's log for today's successful run.
# Sends a Telegram summary: ✓ all green, or lists every failure.
# Cron: 0 23 * * * $WORKSPACE/scripts/pipeline_status.sh >> /opt/data/agentic-os-root/system/logs/pipeline_status.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
LOGS_DIR="${OS_ROOT}/system/logs"
ENV_FILE="/opt/data/home/.claude/channels/telegram/.env"
TELEGRAM_BOT_TOKEN="$(grep -m1 TELEGRAM_BOT_TOKEN "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')"
TELEGRAM_CHAT_ID="6642482228"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
DOW=$(TZ=America/Edmonton date +%u)   # 1=Mon … 7=Sun
LOG_TAG="[pipeline_status]"

echo "$LOG_TAG Health check for $TODAY (DOW=$DOW)"

SUCCESSES=()
FAILURES=()
SKIPPED=()

# check_job <display_name> <logfile> <success_pattern> <schedule: *|1-5|6>
check_job() {
  local name="$1" logfile="$2" pattern="$3" schedule="$4"

  # Determine whether this job is expected today
  case "$schedule" in
    "1-5") [[ $DOW -gt 5 ]] && { SKIPPED+=("$name (weekend)");    return 0; } ;;
    "6")   [[ $DOW -ne 6 ]] && { SKIPPED+=("$name (not Saturday)"); return 0; } ;;
    "7")   [[ $DOW -ne 7 ]] && { SKIPPED+=("$name (not Sunday)");   return 0; } ;;
  esac

  if [[ ! -f "$logfile" ]]; then
    FAILURES+=("$name — no log file yet")
    return
  fi

  # Was the log written today?
  local file_date
  file_date=$(TZ=America/Edmonton date -r "$logfile" +%Y-%m-%d 2>/dev/null || echo "unknown")
  if [[ "$file_date" != "$TODAY" ]]; then
    FAILURES+=("$name — last run $file_date, not today")
    return
  fi

  # Did today's run contain the success signal? (-F = fixed string, not regex)
  if grep -qF "$pattern" "$logfile" 2>/dev/null; then
    SUCCESSES+=("$name")
  else
    # Grab last line of log for context
    local last
    last=$(tail -1 "$logfile" 2>/dev/null || echo "(empty)")
    FAILURES+=("$name — ran today but success signal missing. Last: ${last:0:120}")
  fi
}

# ── Job registry ──────────────────────────────────────────────────────────────
check_job "daily_brief"          "$LOGS_DIR/daily_brief.log"           "Sent to Telegram OK"             "*"
check_job "career_market_search" "$LOGS_DIR/career_market_search.log"  "[career_market_search] Done"     "*"
check_job "jordan_market_review" "$LOGS_DIR/jordan_market_review.log"  "[jordan_market_review] Done"     "*"
check_job "ingest_vectors"       "$LOGS_DIR/ingest_vectors.log"        "COMPLETE"                        "*"
# trading mothballed 2026-07-22 (cron removed, systemd disabled, manifest deprecated) — re-add on revival:
# check_job "trading_close"        "$LOGS_DIR/trading_close.log"         "[trading_close] Done"            "1-5"
check_job "meal_plan"            "$LOGS_DIR/meal_plan.log"             "[generate_meal_plan] Done"       "6"
check_job "amazon_storefront"   "$LOGS_DIR/amazon_storefront.log"     "[amazon_storefront] Done"         "7"

# Daemon check: bridge is a long-running process, not a periodic job — test port liveness
if curl -sf --max-time 3 http://127.0.0.1:8787/api/health > /dev/null 2>&1; then
  SUCCESSES+=("mercurial_bridge (:8787)")
else
  FAILURES+=("mercurial_bridge — :8787 not responding (watchdog should restart within 10 min)")
fi

# ── Build message ─────────────────────────────────────────────────────────────
if [[ ${#FAILURES[@]} -eq 0 ]]; then
  MSG="✅ Pipeline OK — $TODAY

All ${#SUCCESSES[@]} scheduled jobs completed successfully."
else
  FAIL_LINES=""
  for f in "${FAILURES[@]}"; do
    FAIL_LINES="${FAIL_LINES}
❌ $f"
  done

  OK_LINES=""
  for s in "${SUCCESSES[@]}"; do
    OK_LINES="${OK_LINES}
✓ $s"
  done

  MSG="⚠️ Pipeline issues — $TODAY
${FAIL_LINES}

Passed:${OK_LINES}"
fi

echo "$LOG_TAG Message: $MSG"

# ── Send to Telegram ──────────────────────────────────────────────────────────
JSON_PAYLOAD=$(python3 -c "
import json, sys
print(json.dumps({'chat_id': '$TELEGRAM_CHAT_ID', 'text': sys.stdin.read()}))
" <<< "$MSG")

HTTP_STATUS=$(curl -s -o /tmp/pipeline_status_tg.json -w "%{http_code}" \
  -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "$JSON_PAYLOAD")

if [[ "$HTTP_STATUS" == "200" ]]; then
  echo "$LOG_TAG Telegram OK (${#FAILURES[@]} failures, ${#SUCCESSES[@]} successes)"
else
  echo "$LOG_TAG ERROR: Telegram returned HTTP $HTTP_STATUS" >&2
  cat /tmp/pipeline_status_tg.json >&2
fi

# Exit non-zero if there were failures (useful if ever called manually)
[[ ${#FAILURES[@]} -eq 0 ]]
