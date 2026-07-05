#!/bin/bash
# Script to check for new files in raw directory and run finance pipeline if new files are present

RAW_DIR="/opt/data/projects/accounting_and_forecast_new/raw"
PROCESSED_LIST="/opt/data/projects/accounting_and_forecast_new/processed_files.txt"
LOG_FILE="/opt/data/projects/accounting_and_forecast_new/logs/raw_check.log"
HERMES_LAST_RUN="/tmp/finance_hermes_last_run"
MIN_INTERVAL=300  # 5 minutes in seconds

# Ensure processed list exists
if [ ! -f "$PROCESSED_LIST" ]; then
    touch "$PROCESSED_LIST"
fi

# Check if minimum interval has passed since last Hermes run
# This prevents rate-limit errors from calling Hermes on every cron tick
if [ -f "$HERMES_LAST_RUN" ]; then
    LAST_RUN=$(cat "$HERMES_LAST_RUN")
    CURRENT_TIME=$(date +%s)
    TIME_SINCE_RUN=$((CURRENT_TIME - LAST_RUN))

    if [ $TIME_SINCE_RUN -lt $MIN_INTERVAL ]; then
        echo "$(date): Skipping pipeline run - only ${TIME_SINCE_RUN}s since last run (min: ${MIN_INTERVAL}s)" >> "$LOG_FILE"
        exit 0
    fi
fi

# Find new files (not in processed list)
# We use comm to compare sorted lists of all files in raw and processed list
# First, get list of all files in raw directory
mapfile -t RAW_FILES < <(ls -1 "$RAW_DIR"/* 2>/dev/null || true)
# If no files, exit
if [ ${#RAW_FILES[@]} -eq 0 ]; then
    echo "$(date): No files in raw directory." >> "$LOG_FILE"
    exit 0
fi

# Sort the raw files array and convert to lines for comm
printf '%s\n' "${RAW_FILES[@]}" | sort > /tmp/raw_files_sorted.txt
sort "$PROCESSED_LIST" > /tmp/processed_sorted.txt

# Find lines in raw_files_sorted that are not in processed_sorted
NEW_FILES=$(comm -23 /tmp/raw_files_sorted.txt /tmp/processed_sorted.txt)

if [ -n "$NEW_FILES" ]; then
    echo "$(date): New files detected:" >> "$LOG_FILE"
    echo "$NEW_FILES" >> "$LOG_FILE"
    # Run the finance pipeline
    cd /opt/data/projects/accounting_and_forecast_new && ./run_pipeline.sh >> "$LOG_FILE" 2>&1
    PIPELINE_EXIT_CODE=$?
    if [ $PIPELINE_EXIT_CODE -eq 0 ]; then
        echo "$(date): Pipeline run completed successfully." >> "$LOG_FILE"
        # Mark these files as processed by appending to processed list
        echo "$NEW_FILES" >> "$PROCESSED_LIST"
        # Update Hermes last run timestamp to rate-limit future calls
        date +%s > "$HERMES_LAST_RUN"
    else
        echo "$(date): Pipeline run failed with exit code $PIPELINE_EXIT_CODE." >> "$LOG_FILE"
    fi
    # Clean up temp files
    rm -f /tmp/raw_files_sorted.txt /tmp/processed_sorted.txt
else
    echo "$(date): No new files." >> "$LOG_FILE"
    # Clean up temp files
    rm -f /tmp/raw_files_sorted.txt /tmp/processed_sorted.txt
fi