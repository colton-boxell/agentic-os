#!/usr/bin/env bash
# preview-branch.sh — stand up an ISOLATED preview of THIS dashboard checkout
# (e.g. a feature-branch git worktree) on alternate ports, reading the LIVE OS
# data, WITHOUT disturbing the production dashboard on 5180/8787.
#
# Usage:  ./preview-branch.sh [FRONTEND_PORT] [BRIDGE_PORT]
#   defaults: FRONTEND_PORT=5181  BRIDGE_PORT=8788
#   Then point a Cloudflare/SSH tunnel at http://localhost:<FRONTEND_PORT>.
#   Stop:  fuser -k <FRONTEND_PORT>/tcp <BRIDGE_PORT>/tcp
#
# Lessons baked in (from the neural-field expansion, 2026-07-20):
#  1. Ports are env-driven (FRONTEND_PORT / BRIDGE_PORT) in server/*.mjs — no
#     source edits needed to run a second instance beside production.
#  2. OS_ROOT defaults to the LIVE /opt/data/agentic-os-root so /api/* serves the
#     real manifest + logs. The preview reflects reality, not the worktree's copy.
#  3. Never rebuild or checkout in the main tree if another session is working
#     there — run the preview from an isolated worktree instead.
#  4. The neural field only animates from NEW lines in
#     $OS_ROOT/system/logs/vera.log. To watch it react, run a real Vera pass
#     APPENDING to that file (this is exactly what cron does):
#       bash workspace/scripts/orchestrator.sh >> "$OS_ROOT/system/logs/vera.log" 2>&1
#     Running the orchestrator with stdout captured elsewhere feeds the field
#     NOTHING — the script logs to stdout and cron is what redirects to vera.log.
set -euo pipefail
cd "$(dirname "$0")"

FRONTEND_PORT="${1:-5181}"
BRIDGE_PORT="${2:-8788}"
export OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"

echo "[preview] branch: $(git branch --show-current 2>/dev/null || echo '?')"
echo "[preview] building frontend…"
npm run build >/dev/null

echo "[preview] freeing ports ${FRONTEND_PORT}/${BRIDGE_PORT}"
fuser -k "${FRONTEND_PORT}/tcp" "${BRIDGE_PORT}/tcp" 2>/dev/null || true
sleep 1

# setsid → survive this script exiting; logs to /tmp for inspection.
BRIDGE_PORT="$BRIDGE_PORT" OS_ROOT="$OS_ROOT" \
  setsid node server/agentic-bridge.mjs  >/tmp/preview-bridge.log   2>&1 &
FRONTEND_PORT="$FRONTEND_PORT" BRIDGE_PORT="$BRIDGE_PORT" \
  setsid node server/frontend-server.mjs >/tmp/preview-frontend.log 2>&1 &
sleep 2

echo "[preview] bridge   → 127.0.0.1:${BRIDGE_PORT}   (/tmp/preview-bridge.log)"
echo "[preview] frontend → 127.0.0.1:${FRONTEND_PORT} (/tmp/preview-frontend.log)"
echo "[preview] tunnel a browser to http://localhost:${FRONTEND_PORT}"
