#!/usr/bin/env bash
# exam_drill.sh — weekly adaptive practice exams: Red Seal IP + Network+ (education.drill).
# Weights boost sections with weak or missing scores in results/scores.csv.
# Cron: 0 8 * * 6 ${WORKSPACE}/scripts/exam_drill.sh >> /opt/data/agentic-os-root/system/logs/exam_drill.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
LOG_TAG="[exam_drill]"

# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "${OS_ROOT}/system/scripts/lib/common.sh"
with_lock exam_drill

EDU="${OS_ROOT}/workspace/education"
WEEK="$(TZ=America/Edmonton date +%G-W%V)"
FAILED=0

echo "$LOG_TAG Starting at $(date '+%F %T') — week $WEEK"

generate() {
  local bank="$1" count="$2" name="$3"
  local outdir="${EDU}/${bank}/exams/weekly"
  local manifest="${outdir}/${name// /_}_manifest.json"
  if [[ -f "$manifest" ]]; then
    echo "$LOG_TAG ${bank}: already generated for ${WEEK} — skipping"
    return 0
  fi
  if python3 "${EDU}/generate_exam.py" --bank "${EDU}/${bank}" --adaptive \
      -n "$count" --name "$name" --output "$outdir"; then
    echo "$LOG_TAG ${bank}: generated '${name}' (${count} questions)"
  else
    echo "$LOG_TAG ERROR: ${bank} drill generation failed for ${WEEK}" >&2
    FAILED=1
  fi
}

generate red_seal 60 "Red Seal Drill ${WEEK}"
generate network_plus 30 "Network Drill ${WEEK}"
generate aws_developer 25 "AWS Developer Drill ${WEEK}"
generate lfcs 25 "LFCS Drill ${WEEK}"
generate aws_saa 25 "AWS SAA Drill ${WEEK}"

echo "$LOG_TAG Finished at $(date '+%F %T')"
exit "$FAILED"
