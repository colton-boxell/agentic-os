#!/usr/bin/env bash
# send_telegram.sh — thin wrapper; sources common.sh for telegram_send.
set -euo pipefail

MSG="${1:-}"
if [[ -z "$MSG" ]]; then
  echo "[send_telegram] ERROR: no message provided" >&2; exit 1
fi

OS_ROOT="${OS_ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}"
# shellcheck source=./lib/common.sh
source "$(dirname "$0")/lib/common.sh"

telegram_send "$MSG" && echo "[send_telegram] Sent OK" || { echo "[send_telegram] ERROR" >&2; exit 1; }
