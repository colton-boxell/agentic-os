#!/usr/bin/env bash
# Shared Telegram alert sender for agentic OS.
# Usage: send_telegram.sh "message text"
set -euo pipefail

MSG="${1:-}"
if [[ -z "$MSG" ]]; then
  echo "[send_telegram] ERROR: no message provided" >&2
  exit 1
fi

ENV_FILE="/opt/data/home/.claude/channels/telegram/.env"
TELEGRAM_BOT_TOKEN="$(grep -m1 TELEGRAM_BOT_TOKEN "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')"
TELEGRAM_CHAT_ID="6642482228"

JSON_PAYLOAD=$(python3 -c "import json,sys; print(json.dumps({'chat_id':'$TELEGRAM_CHAT_ID','text':sys.stdin.read()}))" <<< "$MSG")

HTTP_STATUS=$(curl -s -o /tmp/send_telegram_resp.json -w "%{http_code}" \
  -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
  -H "Content-Type: application/json" \
  -d "$JSON_PAYLOAD")

if [[ "$HTTP_STATUS" == "200" ]]; then
  echo "[send_telegram] Sent OK"
else
  echo "[send_telegram] ERROR: HTTP $HTTP_STATUS" >&2
  cat /tmp/send_telegram_resp.json >&2
  exit 1
fi
