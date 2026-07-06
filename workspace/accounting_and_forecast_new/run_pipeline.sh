#!/bin/bash
# Full pipeline: ingest → pipeline → report → decide
# Saves financial_statement_YYYYMMDD.md to output/
set -euo pipefail

cd "${OS_ROOT:-/opt/data/agentic-os-root}/workspace/accounting_and_forecast_new"

PYTHON=python3
LOG_DIR=./logs
mkdir -p "$LOG_DIR" output

TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
LOG_FILE="$LOG_DIR/pipeline_$(date '+%Y%m%d_%H%M%S').log"

run_stage() {
    local name="$1"
    local script="$2"
    echo "[$(date '+%H:%M:%S')] Starting $name..." | tee -a "$LOG_FILE"
    if "$PYTHON" "$script" >> "$LOG_FILE" 2>&1; then
        echo "[$(date '+%H:%M:%S')] ✓ $name" | tee -a "$LOG_FILE"
    else
        echo "[$(date '+%H:%M:%S')] ✗ $name FAILED — check $LOG_FILE" | tee -a "$LOG_FILE"
        ./send_telegram.sh "❌ Finance pipeline: $name failed at $TIMESTAMP" 2>/dev/null || true
        exit 1
    fi
}

echo "=== Pipeline run: $TIMESTAMP ===" | tee -a "$LOG_FILE"

run_stage "ingest"   scripts/ingest.py
run_stage "pipeline" scripts/pipeline.py
run_stage "report"   scripts/report.py
run_stage "decide"   scripts/decide.py
run_stage "forecast" scripts/forecast.py

STATEMENT="output/financial_statement_$(date '+%Y%m%d_%H%M%S').md"
FORECAST="output/forecast_$(date '+%Y%m%d_%H%M%S').md"
echo "[$(date '+%H:%M:%S')] Statement written to $STATEMENT" | tee -a "$LOG_FILE"
echo "[$(date '+%H:%M:%S')] Forecast written to $FORECAST" | tee -a "$LOG_FILE"

# Update stable LATEST pointers for downstream consumers
update_latest() {
    local pattern="$1"
    local dest="$2"
    local newest
    newest=$(ls -1 output/${pattern} 2>/dev/null | sort | tail -n 1)
    if [ -n "$newest" ]; then
        { echo "<!-- AUTO-GENERATED: Latest copy of $(basename "$newest"). Regenerated on each pipeline run. Do not edit manually. -->"; echo ""; cat "$newest"; } > "output/$dest"
    fi
}
update_latest "financial_statement_*.md" "LATEST_FINANCIAL_STATEMENT.md"
update_latest "forecast_*.md"            "LATEST_FORECAST.md"
echo "[$(date '+%H:%M:%S')] LATEST pointers updated" | tee -a "$LOG_FILE"

./scripts/send_telegram.sh "✅ Finance pipeline completed at $TIMESTAMP" 2>/dev/null || true
