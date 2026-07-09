#!/usr/bin/env bash
# orchestrator.sh — Vera: agentic OS orchestrator (sense→decide→act)
# Active hours:  */10 6-14 * * * TZ=America/Edmonton ${WORKSPACE}/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
# Overnight:     0 * * * *        TZ=America/Edmonton ${WORKSPACE}/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
set -euo pipefail

# Run-lock: skip pass if a prior invocation is still running
LOCK_FILE=/tmp/vera-orchestrator.lock
exec 9>"$LOCK_FILE"
flock -n 9 || { echo "[$(date -Iseconds)] [WARN] [vera] orchestrator already running — skipping"; exit 0; }

export HERMES_HOME="${HERMES_HOME:-/opt/data}"
export OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
export HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"

"${OS_ROOT}/system/scripts/preflight.sh" vera || exit 1

exec /usr/bin/python3 "${OS_ROOT}/system/scripts/orchestrator.py"
