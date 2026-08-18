#!/usr/bin/env bash
# orion_ingest.sh — daily cron entrypoint for Orion (engineering.orion).
# Ingests configured RSS feeds via Ren's relay, filters, synthesizes, writes
# the daily digest, and files self-improvement proposals. See:
#   docs/superpowers/specs/2026-08-17-orion-agent-design.md
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "orion_ingest"   # holds fd 9 for the rest of this process; flock released on exit
python3 "$OS_ROOT/workspace/scripts/orion_ingest.py"
