#!/usr/bin/env bash
#
# run_cycle.sh - wrapper for the statistical arbitrage strategy.
# Invoked by cron every 5 minutes during market hours.
# The strategy self-gates on market close (exits cleanly if hour >= 14 MDT).
#
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
TRADING_DIR="${OS_ROOT}/workspace/trading"
ENV_FILE="${TRADING_DIR}/.env"
STRATEGY="${TRADING_DIR}/quant/strategy.py"
LOG_FILE="${TRADING_DIR}/trading.log"
LEARNINGS_FILE="${TRADING_DIR}/LEARNINGS.md"
NO_SIGNAL_COUNT_FILE="$(dirname "${LOG_FILE}")/no_signal_count"
MAX_LOG_BYTES=$((10 * 1024 * 1024))  # 10 MB
NO_SIGNAL_LIMIT=3

log() { echo "$(date '+%Y-%m-%d %H:%M:%S %Z') [run_cycle] $*" >> "${LOG_FILE}"; }

# Rotate the log if it has grown past the size limit.
if [[ -f "${LOG_FILE}" ]]; then
    size=$(wc -c < "${LOG_FILE}" 2>/dev/null || echo 0)
    if (( size > MAX_LOG_BYTES )); then
        mv "${LOG_FILE}" "${LOG_FILE}.$(date +%s)"
        touch "${LOG_FILE}"
        find "$(dirname "${LOG_FILE}")" -name "$(basename "${LOG_FILE}").*" -mtime +7 -delete
        log "log exceeded ${MAX_LOG_BYTES} bytes; rotated"
    fi
fi

# Load Alpaca credentials (APCA_API_KEY_ID / APCA_API_SECRET_KEY).
if [[ -f "${ENV_FILE}" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
else
    log "ERROR: ${ENV_FILE} not found"
    exit 1
fi

# Prefer the Hermes venv which has statsmodels; fall back to system python3.
PYTHON="/opt/hermes/.venv/bin/python3"
if [[ ! -x "${PYTHON}" ]]; then
    PYTHON="$(command -v python3)"
fi

# Verify statsmodels is importable before invoking the strategy.
"${PYTHON}" -c "import statsmodels" 2>/dev/null || { log "ERROR: statsmodels not importable"; exit 1; }

log "starting cycle"

# Run strategy, capturing stdout+stderr for validation and logging.
set +e
strategy_output=$("${PYTHON}" "${STRATEGY}" --once 2>&1)
strategy_exit=$?
set -e

echo "${strategy_output}" >> "${LOG_FILE}"
log "cycle finished (exit ${strategy_exit})"

# Validate strategy output: require orders_placed > 0 OR reason: no_signal.
if echo "${strategy_output}" | grep -qE '"orders_placed"\s*:\s*[1-9][0-9]*' || \
   echo "${strategy_output}" | grep -q '"reason": "no_signal"'; then
    echo 0 > "${NO_SIGNAL_COUNT_FILE}"
else
    count=$(( $(cat "${NO_SIGNAL_COUNT_FILE}" 2>/dev/null || echo 0) + 1 ))
    echo "${count}" > "${NO_SIGNAL_COUNT_FILE}"
    if (( count >= NO_SIGNAL_LIMIT )); then
        log "WARNING: ${count} consecutive cycles with unrecognised strategy output"
    fi
fi

if [[ ${strategy_exit} -ne 0 ]]; then
    exit "${strategy_exit}"
fi

# Record successful completion. LEARNINGS_FILE is the canonical success marker.
# The agentic-os .last_success path is fulfilled via a one-time symlink rather
# than a duplicate write, so both paths stay in sync without drift.
echo "$(TZ=America/Edmonton date +%Y-%m-%d) — run completed successfully" >> "${LEARNINGS_FILE}"
LAST_SUCCESS_LINK="${OS_ROOT}/data/trading/.last_success"
if [[ ! -L "${LAST_SUCCESS_LINK}" ]]; then
    mkdir -p "$(dirname "${LAST_SUCCESS_LINK}")"
    ln -sf "${LEARNINGS_FILE}" "${LAST_SUCCESS_LINK}"
fi
