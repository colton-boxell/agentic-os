#!/usr/bin/env bash
# system_medic.sh — cron wrapper for system_medic.py (tenet-compliance repair).
# Cron: */30 * * * * /bin/bash $WORKSPACE/scripts/system_medic.sh >> /opt/data/agentic-os-root/system/logs/system_medic.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
LOG_TAG="[system_medic]"

echo "$LOG_TAG Running at $(TZ=America/Edmonton date)"
/usr/bin/python3 "${OS_ROOT}/system/scripts/system_medic.py"
echo "$LOG_TAG Done"
