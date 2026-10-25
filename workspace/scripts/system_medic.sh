#!/usr/bin/env bash
# system_medic.sh — cron wrapper for system_medic.py (tenet-compliance repair
# + runtime-failure sweep, see system_medic.py's module docstring).
# Cron: */30 * * * * /bin/bash $WORKSPACE/scripts/system_medic.sh >> /opt/data/agentic-os-root/system/logs/devops.medic.log 2>&1
# (devops.medic.log, not system_medic.log — matches manifest.json's
# automation.log for devops.medic, so Vera's agent_failure rule can see this
# agent too.)
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
LOG_TAG="[system_medic]"

echo "$LOG_TAG Running at $(TZ=America/Edmonton date)"
/usr/bin/python3 "${OS_ROOT}/system/scripts/system_medic.py"
echo "$LOG_TAG Done"
