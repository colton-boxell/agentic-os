#!/bin/bash
# Script to check for new files in raw directory and run finance pipeline if new files are present

RAW_DIR="/opt/data/projects/accounting_and_forecast/raw"
PROCESSED_LIST="/opt/data/projects/accounting_and_forecast/processed_files.txt"
LOG_FILE="/opt/data/projects/accounting_and_forecast/logs/raw_check.log"

# Ensure processed list exists
if [ ! -f "$PROCESSED_LIST" ]; then
    touch "$PROCESSED_LIST"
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
    cd /opt/data/projects/accounting_and_forecast && ./run_pipeline.sh >> "$LOG_FILE" 2>&1
    PIPELINE_EXIT_CODE=$?
    if [ $PIPELINE_EXIT_CODE -eq 0 ]; then
        echo "$(date): Pipeline run completed successfully." >> "$LOG_FILE"
        # Mark these files as processed by appending to processed list
        echo "$NEW_FILES" >> "$PROCESSED_LIST"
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