#!/bin/bash
# Telegram notification script for finance pipeline
# Requires: curl
# Config file: ~/.finance_opt/.telegram_config with format:
# TELEGRAM_BOT_TOKEN=your_token_here
# TELEGRAM_CHAT_ID=your_chat_id_here

CONFIG_FILE="/opt/data/accounting_and_forecast/.telegram_config"

if [ ! -f "$CONFIG_FILE" ]; then
    echo "Telegram config file not found: $CONFIG_FILE"
    echo "Please create it with TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID"
    exit 1
fi

# Load config
source "$CONFIG_FILE"

if [ -z "$TELEGRAM_BOT_TOKEN" ] || [ -z "$TELEGRAM_CHAT_ID" ]; then
    echo "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set in $CONFIG_FILE"
    exit 1
fi

MESSAGE="$1"
if [ -z "$MESSAGE" ]; then
    MESSAGE="Finance pipeline notification"
fi

# Send message via Telegram Bot API
curl -s -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
     -d chat_id="${TELEGRAM_CHAT_ID}" \
     -d text="${MESSAGE}" \
     -d parse_mode="Markdown" > /dev/null

# Optional: check response
# We could capture output and log errors, but for simplicity we just send.