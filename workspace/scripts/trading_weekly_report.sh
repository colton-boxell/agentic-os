#!/usr/bin/env bash
# trading_weekly_report.sh — Sunday-evening trading performance summary → Telegram.
# Local computation (trading_weekly_report.py); optional free-model narrative on top.
# Cron: 0 18 * * 0 /opt/data/projects/scripts/trading_weekly_report.sh >> /opt/data/agentic-os-root/system/logs/trading_weekly_report.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
LOG_TAG="[trading_weekly_report]"

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${OS_ROOT}/system/scripts/lib/common.sh"
with_lock trading_weekly_report

echo "$LOG_TAG Starting at $(date '+%F %T')"

if ! REPORT=$(/usr/bin/python3 /opt/data/projects/scripts/trading_weekly_report.py); then
  echo "$LOG_TAG ERROR: report generation failed" >&2
  telegram_send "⚠️ Vera alert: trading weekly report failed to generate." || true
  exit 1
fi

# Optional one-paragraph narrative from a free model; report goes out either way.
NARRATIVE=""
if NARRATIVE=$(hermes_call_with_retry 1 120 0 -- \
    "$HERMES_BIN" chat -Q -q "You are the Risk Engine for a statistical arbitrage paper-trading system. In 2-3 plain sentences, interpret this weekly report for the owner. No advice to go live, no hype, flag anything concerning: ${REPORT}" \
    -m google/gemini-2.5-flash) && [[ ${#NARRATIVE} -ge 40 && ${#NARRATIVE} -le 1200 ]]; then
  REPORT="${REPORT}

Risk Engine's read: ${NARRATIVE}"
else
  echo "$LOG_TAG WARN: narrative unavailable — sending numeric report only" >&2
fi

if telegram_send "$REPORT"; then
  echo "$LOG_TAG Done — report sent (${#REPORT} chars)"
else
  echo "$LOG_TAG ERROR: Telegram delivery failed" >&2
  exit 1
fi
