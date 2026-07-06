#!/usr/bin/env bash
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# ui_watcher.sh — User Interviews study watcher.
# Checks for new studies matching trades/instrumentation profile.
# Sends Telegram alert for each new match.
# Cron: 0 8,11,14,17,20 * * 1-5
set -euo pipefail

ENV_FILE="/opt/data/.env"
SCRIPT="${WORKSPACE}/petty_cash/ui_watcher.py"
LOG_TAG="[ui_watcher]"
SEND_TG="/opt/data/agentic-os-root/system/scripts/send_telegram.sh"
LAST_SUCCESS="/opt/data/agentic-os-root/data/petty_cash/.ui_watcher_last_success"
PYTHON="/opt/hermes/.venv/bin/python3"
[[ ! -x "$PYTHON" ]] && PYTHON="$(command -v python3)"

echo "$(TZ=America/Edmonton date '+%Y-%m-%d %H:%M:%S %Z') $LOG_TAG starting"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "$LOG_TAG ERROR: .env not found at $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

if [[ -z "${UI_EMAIL:-}" || -z "${UI_PASSWORD:-}" ]]; then
  echo "$LOG_TAG ERROR: UI_EMAIL or UI_PASSWORD missing from $ENV_FILE" >&2
  "$SEND_TG" "⚠️ User Interviews watcher: UI_EMAIL or UI_PASSWORD not set in .env" || true
  exit 1
fi

# Run watcher — capture output, preserve exit code
output=$("$PYTHON" "$SCRIPT" 2>&1) || {
  echo "$LOG_TAG script exited non-zero"
  echo "$output"
  "$SEND_TG" "⚠️ User Interviews watcher failed — check ui_watcher.log" || true
  exit 1
}

echo "$output"

# Parse and send one Telegram message per matched study
while IFS= read -r line; do
  if [[ "$line" == ALERT:* ]]; then
    msg="${line#ALERT:}"
    "$SEND_TG" "$msg" && echo "$LOG_TAG Telegram alert sent"
  fi
done <<< "$output"

TZ=America/Edmonton date +%Y-%m-%dT%H:%M:%S > "$LAST_SUCCESS"
echo "$(TZ=America/Edmonton date '+%Y-%m-%d %H:%M:%S %Z') $LOG_TAG done"
