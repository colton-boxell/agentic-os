#!/usr/bin/env bash
# iris_plan.sh — Iris: planning & decomposition agent entrypoint.
# Triggered by Vera (system/vera/rules.yaml) with NO args == --all, or by hand:
#   iris_plan.sh                 # plan everything (global + all projects)
#   iris_plan.sh --global        # global docs/TODO.md only
#   iris_plan.sh <project>       # one project's TODO.md
#   iris_plan.sh --dry-run --global
set -euo pipefail
export HERMES_HOME="${HERMES_HOME:-/opt/data}"
export OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
export HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
export IRIS_MODEL="${IRIS_MODEL:-nvidia/nemotron-3-ultra-550b-a55b:free}"

"${OS_ROOT}/system/scripts/preflight.sh" iris || exit 1
exec /usr/bin/python3 "${OS_ROOT}/system/scripts/iris_plan.py" "$@"
