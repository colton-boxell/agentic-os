#!/usr/bin/env bash
# Regression test: a board request whose filename doesn't embed its id
# (the exact shape that jammed the queue on 2026-07-24/25 — see
# reference_bus_reply_loop memory) must still be found, routed, and moved
# to processed by id-content lookup, not just filename glob.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
GATEWAY="$HERE/../board_gateway.sh"

OS_ROOT="$(mktemp -d)"
export OS_ROOT
mkdir -p "$OS_ROOT/system/bus/board/inbox" "$OS_ROOT/system/bus/board/processed" \
         "$OS_ROOT/system/bus/board/verdicts" "$OS_ROOT/system/logs" \
         "$OS_ROOT/system/bus/contracting.dispatcher/inbox"

REQ_ID="ctr-digest-9999"
# Filename deliberately does NOT end in "-${REQ_ID}.json" — reproduces the bug.
cat > "$OS_ROOT/system/bus/board/inbox/20260101T000000-contracting-digest.json" <<JSON
{"id": "${REQ_ID}", "from": "contracting.dispatcher", "to": "board",
 "subject": "test digest", "body": "test", "thread": null,
 "type": "request", "ts": "2026-01-01T00:00:00-06:00"}
JSON

bash "$GATEWAY" --reply "no ${REQ_ID}" >/tmp/board_gateway_test.out 2>&1 || {
  cat /tmp/board_gateway_test.out; echo "FAIL: gateway exited non-zero"; exit 1;
}

# 1. Verdict must reach the requester's inbox, not the "unknown" fallback dir.
verdict_count=$(find "$OS_ROOT/system/bus/contracting.dispatcher/inbox" -name '*verdict*.json' | wc -l)
[[ "$verdict_count" -eq 1 ]] || { echo "FAIL: verdict not routed to requester (got $verdict_count)"; exit 1; }

# 2. The stale-named request file must be moved out of the inbox.
remaining=$(find "$OS_ROOT/system/bus/board/inbox" -name '*.json' | wc -l)
[[ "$remaining" -eq 0 ]] || { echo "FAIL: request still stuck in inbox"; exit 1; }

# 3. ...and it must land in processed/.
moved=$(find "$OS_ROOT/system/bus/board/processed" -name '*.json' | wc -l)
[[ "$moved" -eq 1 ]] || { echo "FAIL: request not moved to processed"; exit 1; }

rm -rf "$OS_ROOT"
echo "PASS"
