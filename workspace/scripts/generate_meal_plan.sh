#!/usr/bin/env bash
# generate_meal_plan.sh — Weekly meal plan generator, run Saturday to produce next week's plan.
# Generates for next ISO week so the plan is ready before Monday starts.
# Cron: 0 9 * * 6 $WORKSPACE/scripts/generate_meal_plan.sh >> /opt/data/agentic-os-root/system/logs/meal_plan.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
LOG_TAG="[generate_meal_plan]"
SCRIPT="$WORKSPACE/grocery_planning/scripts/generate_plan.py"

# Compute next ISO week (7 days from today)
NEXT_WEEK=$(TZ=America/Edmonton python3 -c "
from datetime import datetime, timedelta
d = datetime.today() + timedelta(days=7)
y, w, _ = d.isocalendar()
print(f'{y}-W{w:02d}')
")

echo "$LOG_TAG Running at $(TZ=America/Edmonton date) — generating plan for $NEXT_WEEK"

cd "$WORKSPACE/grocery_planning"
/usr/bin/python3 "$SCRIPT" --week "$NEXT_WEEK"

echo "$LOG_TAG Done — week_${NEXT_WEEK//-/_}.md written to weekly/"
