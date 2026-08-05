#!/usr/bin/env bash
# raw_watch_daemon.sh — inotify loop on raw/: any new statement file triggers
# check_raw_and_run.sh (which dedups against processed_files.txt and runs the
# pipeline). Long-running; started/kept alive by raw_watch_watchdog.sh.
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
PROJ_DIR="$OS_ROOT/workspace/accounting_and_forecast_new"
RAW_DIR="$PROJ_DIR/raw"
LOG_FILE="$PROJ_DIR/logs/raw_watch_daemon.log"
LOG_TAG="[raw_watch_daemon]"
PID_FILE="/tmp/finance_raw_watch_daemon.pid"

mkdir -p "$RAW_DIR" "$PROJ_DIR/logs"
echo "$$" > "$PID_FILE"
echo "$LOG_TAG watching $RAW_DIR (pid $$, $(date '+%F %T'))" >> "$LOG_FILE"

inotifywait -m -e close_write -e moved_to --format '%f' "$RAW_DIR" 2>>"$LOG_FILE" |
while read -r _file; do
    # Debounce: a multi-file drop (e.g. scp of several statements) fires many
    # events in quick succession — settle before running the pipeline once.
    sleep 5
    echo "$LOG_TAG change detected, invoking check_raw_and_run.sh ($(date '+%F %T'))" >> "$LOG_FILE"
    "$PROJ_DIR/scripts/check_raw_and_run.sh" >> "$LOG_FILE" 2>&1
done
