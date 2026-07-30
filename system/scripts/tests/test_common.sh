#!/usr/bin/env bash
# test_common.sh — self-check for common.sh's run-id + emit_event machinery.
# Run: bash system/scripts/tests/test_common.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP_ROOT=$(mktemp -d)
trap 'rm -rf "$TMP_ROOT"' EXIT

pass=0 fail=0
assert_eq() {
  local desc="$1" expected="$2" actual="$3"
  if [[ "$expected" == "$actual" ]]; then
    pass=$((pass + 1))
  else
    fail=$((fail + 1))
    echo "FAIL: $desc — expected [$expected] got [$actual]"
  fi
}
assert_true() {
  local desc="$1" cond="$2"
  if [[ "$cond" == "1" ]]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL: $desc"; fi
}

# --- Test 1: a sourced script gets a run_id, an agent_id, and run_start/run_end ---
mkdir -p "$TMP_ROOT/system/logs"
OS_ROOT="$TMP_ROOT" bash -c "
  source '$HERE/../lib/common.sh'
  emit_event fetch ok 'url=https://example.com'
  emit_event infer error 'model=test'
"
EVENTS="$TMP_ROOT/system/logs/events.jsonl"
assert_true "events.jsonl was created" "$([[ -f "$EVENTS" ]] && echo 1 || echo 0)"
LINE_COUNT=$(wc -l < "$EVENTS")
assert_eq "4 lines: run_start, fetch, infer, run_end" "4" "$LINE_COUNT"

read_field() { python3 -c "import json,sys; print(json.loads(sys.argv[1])[sys.argv[2]])" "$1" "$2"; }

L1=$(sed -n '1p' "$EVENTS"); L2=$(sed -n '2p' "$EVENTS")
L3=$(sed -n '3p' "$EVENTS"); L4=$(sed -n '4p' "$EVENTS")

assert_eq "line 1 op=run_start"  "run_start" "$(read_field "$L1" op)"
assert_eq "line 2 op=fetch"      "fetch"     "$(read_field "$L2" op)"
assert_eq "line 2 outcome=ok"    "ok"        "$(read_field "$L2" outcome)"
assert_eq "line 3 op=infer"      "infer"     "$(read_field "$L3" op)"
assert_eq "line 3 outcome=error" "error"     "$(read_field "$L3" outcome)"
assert_eq "line 4 op=run_end"    "run_end"   "$(read_field "$L4" op)"
assert_eq "line 4 outcome=ok (script exited 0)" "ok" "$(read_field "$L4" outcome)"

RUN_ID_1=$(read_field "$L1" run_id)
RUN_ID_4=$(read_field "$L4" run_id)
assert_eq "run_id constant across the run" "$RUN_ID_1" "$RUN_ID_4"

SEQ1=$(read_field "$L1" seq); SEQ4=$(read_field "$L4" seq)
assert_eq "seq is monotonic (run_start=1, run_end=4)" "1,4" "$SEQ1,$SEQ4"

# --- Test 2: a nonzero exit still emits run_end with outcome=error ---
: > "$EVENTS"
OS_ROOT="$TMP_ROOT" bash -c "
  source '$HERE/../lib/common.sh'
  exit 3
" || true
LAST_LINE=$(tail -n1 "$EVENTS")
assert_eq "run_end outcome=error on nonzero exit" "error" "$(read_field "$LAST_LINE" op | true; read_field "$LAST_LINE" outcome)"

# --- Test 3: a script that chains its own EXIT trap still gets run_end ---
: > "$EVENTS"
OS_ROOT="$TMP_ROOT" bash -c "
  source '$HERE/../lib/common.sh'
  MARKER=\"$TMP_ROOT/chained\"
  trap '_aos_emit_run_end \$?; touch \"\$MARKER\"' EXIT
"
assert_true "chained trap's own cleanup still ran" "$([[ -f "$TMP_ROOT/chained" ]] && echo 1 || echo 0)"
CHAIN_LAST=$(tail -n1 "$EVENTS")
assert_eq "chained trap still emits run_end" "run_end" "$(read_field "$CHAIN_LAST" op)"

# --- Test 4: a child subprocess that inherits AOS_RUN_ID/AOS_RUN_STARTED does
# NOT re-emit run_start and does NOT re-own run_end — while the parent's own
# run_end still fires correctly on the parent's exit (Finding 1 regression test).
: > "$EVENTS"
CHILD_MARKER="$TMP_ROOT/child_done"
OS_ROOT="$TMP_ROOT" bash -c "
  source '$HERE/../lib/common.sh'
  # child subprocess inherits AOS_RUN_ID/AOS_AGENT_ID/AOS_RUN_STARTED via export
  bash -c \"source '$HERE/../lib/common.sh'; touch '$CHILD_MARKER'\"
"
assert_true "child subprocess ran" "$([[ -f "$CHILD_MARKER" ]] && echo 1 || echo 0)"
LINE_COUNT_NESTED=$(wc -l < "$EVENTS")
assert_eq "only 2 lines total: parent run_start + parent run_end (child emits neither)" "2" "$LINE_COUNT_NESTED"
NL1=$(sed -n '1p' "$EVENTS"); NL2=$(sed -n '2p' "$EVENTS")
assert_eq "line 1 op=run_start (parent only)" "run_start" "$(read_field "$NL1" op)"
assert_eq "line 2 op=run_end (parent only, child didn't re-own it)" "run_end" "$(read_field "$NL2" op)"
NESTED_RUN_ID_1=$(read_field "$NL1" run_id)
NESTED_RUN_ID_2=$(read_field "$NL2" run_id)
assert_eq "run_id is the same for parent's run_start and run_end" "$NESTED_RUN_ID_1" "$NESTED_RUN_ID_2"

echo "----"
echo "pass=$pass fail=$fail"
[[ $fail -eq 0 ]]
