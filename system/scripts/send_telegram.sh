#!/usr/bin/env bash
# Shared Telegram alert sender for agentic OS — thin wrapper over lib/common.sh.
# Usage: send_telegram.sh "message text"
set -euo pipefail

MSG="${1:-}"
if [[ -z "$MSG" ]]; then
  echo "[send_telegram] ERROR: no message provided" >&2
  exit 1
fi

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "$(dirname "$0")/lib/common.sh"

if telegram_send "$MSG"; then
  echo "[send_telegram] Sent OK"
else
  echo "[send_telegram] ERROR: delivery failed" >&2
  exit 1
fi
