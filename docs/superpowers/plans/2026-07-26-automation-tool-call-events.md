# Tool-Call Event Stream (Phase 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every agent run a shared `run_id` and emit its tool-call primitives (`fetch/infer/emit/write/exec` + `run_start/run_end`) as one ordered, correlatable stream (`system/logs/events.jsonl`), exposed live over the dashboard bridge's existing SSE — the foundation the "signal chain" automation-tab view (Phase 2) and drag-to-compose (Phase 3) will read from. Those two phases are deliberately **not** in this plan — they get planned against the real event shape once this ships.

**Architecture:** Agents are plain bash/Python scripts (not LLM tool-use loops); Vera launches them via `subprocess.Popen`. Rather than editing 66 agent scripts, this plan instruments the **shared chokepoints** every agent already routes through: `system/scripts/lib/common.sh` (the emitter + run lifecycle), `bus.py` (emit), the Ren daemon (fetch), and `orchestrator.py` (run_id minting at launch). Two scripts bypass `common.sh`'s Hermes helper entirely (`career_market_search.sh`, `amazon_storefront.sh`) and get direct, minimal instrumentation at their own call sites. Product-write detection is deferred to Phase 2's bridge `fs.watch` (per the approved design) and is out of scope here except for the event vocabulary it will consume.

**Tech Stack:** bash, Python 3 (stdlib only — no new deps), Node.js (`node:test` for the one new pure-logic module).

## Global Constraints

- No new dependencies (no `jq`, no `uuidgen` — neither is installed; use `/proc/sys/kernel/random/uuid` with a `python3 -c 'import uuid...'` fallback, and existing `python3 -c` one-liners for JSON, matching `common.sh:40`'s existing convention).
- Additive/emit-only: no existing script's control flow, retry semantics, or exit codes may change. Instrumentation wraps existing calls; it does not replace them (e.g. do NOT route the two stragglers through `hermes_call_with_retry` — that would change their retry behavior).
- Timezone: America/Edmonton for all timestamps (matches `bus.py`'s `_EDMONTON` and `orchestrator.py`'s `EDMONTON`).
- Every event line is one JSON object per line in `system/logs/events.jsonl`, unlocked `open(...).append` (matches `bus.py`'s `_log()` precedent — no flock needed for single small lines).
- Event shape (all ops): `{ts, run_id, agent, op, outcome, detail, seq}` where `op ∈ {run_start, run_end, fetch, infer, emit, write, exec}`, `outcome ∈ {ok, error, skip}`, `detail` is a free-form string of `key=value` pairs (matches `bus.py`'s existing detail-string convention), `seq` is a per-run monotonic counter starting at 1.
- A script that sets its own `EXIT` trap must chain the emitter's: `trap '_aos_emit_run_end $?; <your own cleanup>' EXIT` — bash keeps only the last-registered trap per signal, so an unchained trap silently drops `run_end`. (`amazon_storefront.sh` is the one script this plan touches that already has its own trap.)
- Follow existing file/log conventions exactly: Python scripts use their existing `logging` setup and prose+key=value log lines; `bus.py` keeps its tab-delimited `_log()` format; bash scripts keep their `[$LOG_TAG]`-prefixed echo lines.

---

### Task 1: `emit_event` + run lifecycle in `common.sh`

**Files:**
- Modify: `system/scripts/lib/common.sh`
- Test: `system/scripts/tests/test_common.sh` (new — no bash test harness exists yet in this repo; a small assert-based script matching the project's "one runnable check" convention)

**Interfaces:**
- Produces: `AOS_RUN_ID` (exported env var, string), `AOS_AGENT_ID` (exported env var, string), `emit_event <op> <outcome> [detail]` (function; appends one JSON line to `system/logs/events.jsonl`), `_aos_emit_run_end <exit_code>` (function; scripts with their own `EXIT` trap must call this explicitly).
- Consumes: nothing (this is the root chokepoint).

- [ ] **Step 1: Write the failing test**

Create `system/scripts/tests/test_common.sh`:

```bash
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

echo "----"
echo "pass=$pass fail=$fail"
[[ $fail -eq 0 ]]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `bash system/scripts/tests/test_common.sh`
Expected: FAIL — `events.jsonl was created` fails (no such file), since `emit_event`/`AOS_RUN_ID`/`AOS_AGENT_ID` don't exist yet in `common.sh`.

- [ ] **Step 3: Implement in `common.sh`**

Add after line 8 (`export OS_ROOT WORKSPACE`) and before the `load_env` function:

```bash
# ── Tool-call event stream (run id + emit_event) ────────────────────────────
# Every sourcing script gets a run id (Vera pre-sets AOS_RUN_ID/AOS_AGENT_ID via
# Popen env for launched agents; cron-launched scripts self-mint here) and an
# emit_event() helper that appends one JSON line per tool-call primitive to
# system/logs/events.jsonl. run_start/run_end bracket the whole script via an
# EXIT trap — scripts that set their own EXIT trap MUST chain _aos_emit_run_end
# (see header comment below on with_lock/hermes_call_with_retry for the pattern).
AOS_RUN_ID="${AOS_RUN_ID:-$(cat /proc/sys/kernel/random/uuid 2>/dev/null || python3 -c 'import uuid; print(uuid.uuid4())')}"
AOS_AGENT_ID="${AOS_AGENT_ID:-$(basename "${0%.sh}")}"
export AOS_RUN_ID AOS_AGENT_ID

_AOS_EVENTS_LOG="${OS_ROOT}/system/logs/events.jsonl"
_AOS_SEQ=0

# emit_event <op> <outcome> [detail]
#   op:      run_start | run_end | fetch | infer | emit | write | exec
#   outcome: ok | error | skip
#   detail:  free-form "key=value key2=value2" string (optional)
emit_event() {
  local op="$1" outcome="$2" detail="${3:-}"
  _AOS_SEQ=$((_AOS_SEQ + 1))
  mkdir -p "$(dirname "$_AOS_EVENTS_LOG")"
  AOS_RUN_ID="$AOS_RUN_ID" AOS_AGENT_ID="$AOS_AGENT_ID" AOS_OP="$op" \
    AOS_OUTCOME="$outcome" AOS_DETAIL="$detail" AOS_SEQ="$_AOS_SEQ" \
    python3 -c '
import json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.stdout.write(json.dumps({
    "ts": datetime.now(ZoneInfo("America/Edmonton")).isoformat(),
    "run_id": os.environ["AOS_RUN_ID"],
    "agent": os.environ["AOS_AGENT_ID"],
    "op": os.environ["AOS_OP"],
    "outcome": os.environ["AOS_OUTCOME"],
    "detail": os.environ.get("AOS_DETAIL", ""),
    "seq": int(os.environ["AOS_SEQ"]),
}) + "\n")
' >> "$_AOS_EVENTS_LOG" 2>/dev/null
  # ponytail: python3 fork per event is fine at agent-script call volumes (a
  # few dozen events/run); switch to a persistent writer if that ever changes.
}

# _aos_emit_run_end <exit_code> — called by the EXIT trap below. Scripts that
# register their own EXIT trap must chain this explicitly:
#   trap '_aos_emit_run_end $?; <your cleanup>' EXIT
_aos_emit_run_end() {
  local rc="${1:-0}"
  emit_event run_end "$([[ "$rc" == "0" ]] && echo ok || echo error)" "exit_code=$rc"
}

emit_event run_start ok
trap '_aos_emit_run_end $?' EXIT
```

- [ ] **Step 4: Run test to verify it passes**

Run: `bash system/scripts/tests/test_common.sh`
Expected: `pass=13 fail=0` (exit 0)

- [ ] **Step 5: Commit**

```bash
git add system/scripts/lib/common.sh system/scripts/tests/test_common.sh
git commit -m "feat(events): add run_id + emit_event tool-call emitter to common.sh"
```

---

### Task 2: `run_id` on bus emit events

**Files:**
- Modify: `system/scripts/bus.py:57-65` (`_log`), `system/bus/schema.json`
- Test: `system/scripts/tests/test_bus.py` (extend existing file)

**Interfaces:**
- Consumes: `AOS_RUN_ID` env var (from Task 1; absent when `bus.py` is invoked outside an instrumented script — must degrade gracefully to no `run_id` field).
- Produces: `bus.log` lines gain an optional trailing `\trun_id=<id>` field when `AOS_RUN_ID` is set; `schema.json` gains an optional top-level `run_id` string property so a sender may include it in the message body without triggering `additionalProperties: false` rejection.

- [ ] **Step 1: Write the failing test**

Add to `system/scripts/tests/test_bus.py` (append a new test function near the existing `_log`/send tests — follow the file's existing `unittest`-free pytest-function style visible at the top of the file):

```python
def test_log_line_includes_run_id_from_env(tmp_path, monkeypatch):
    """bus.py._log appends run_id=<AOS_RUN_ID> when the env var is set."""
    monkeypatch.setenv("OS_ROOT", str(tmp_path))
    monkeypatch.setenv("AOS_RUN_ID", "test-run-abc123")
    import importlib
    import bus
    importlib.reload(bus)
    bus._reload_paths()

    bus._log("send", "ok", "id=msg1 from=a to=b")

    log_path = tmp_path / "system" / "logs" / "bus.log"
    line = log_path.read_text().strip()
    assert "run_id=test-run-abc123" in line
    assert line.endswith("run_id=test-run-abc123")


def test_log_line_omits_run_id_when_env_unset(tmp_path, monkeypatch):
    """No AOS_RUN_ID set -> no run_id field at all (no bare 'run_id=' either)."""
    monkeypatch.setenv("OS_ROOT", str(tmp_path))
    monkeypatch.delenv("AOS_RUN_ID", raising=False)
    import importlib
    import bus
    importlib.reload(bus)
    bus._reload_paths()

    bus._log("send", "ok", "id=msg1")

    log_path = tmp_path / "system" / "logs" / "bus.log"
    line = log_path.read_text().strip()
    assert "run_id=" not in line
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -k run_id -v`
Expected: FAIL — `run_id=test-run-abc123` not found in the log line (current `_log` never reads `AOS_RUN_ID`).

- [ ] **Step 3: Implement in `bus.py`**

Replace `_log` (`bus.py:57-65`):

```python
def _log(action: str, outcome: str, detail: str = "") -> None:
    """Write a structured log line to bus.log."""
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(_EDMONTON).isoformat()
    line = f"{ts}\tagent=bus\taction={action}\toutcome={outcome}"
    if detail:
        line += f"\tdetail={detail}"
    run_id = os.environ.get("AOS_RUN_ID", "")
    if run_id:
        line += f"\trun_id={run_id}"
    with _LOG_PATH.open("a") as f:
        f.write(line + "\n")
```

Add to `system/bus/schema.json`, inside `"properties"` (after the `"project"` property, before `"action"`, keeping the object valid — this is additive and optional, so `"required"` at `schema.json:7` is untouched):

```json
    "run_id": {
      "type": "string",
      "description": "Optional tool-call correlation id (AOS_RUN_ID) of the agent run that sent this message",
      "minLength": 1
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -v`
Expected: all tests PASS, including the two new ones.

- [ ] **Step 5: Commit**

```bash
git add system/scripts/bus.py system/bus/schema.json system/scripts/tests/test_bus.py
git commit -m "feat(events): thread AOS_RUN_ID into bus.log lines; allow optional run_id in messages"
```

---

### Task 3: Ren daemon — run_id passthrough + per-fetch outcome logging

**Files:**
- Modify: `workspace/network_coordinator/daemon.py` (`send_reply` at `:220-238`, `process_message` at `:697-776`, `deterministic_fetch` at `:419-456`)
- Test: `workspace/network_coordinator/tests/test_events.py` (new)

**Interfaces:**
- Consumes: an inbound bus message's optional `msg["run_id"]` field (Task 2's schema addition; absent on requests from un-instrumented senders — must degrade to `""`, never raise).
- Produces: `network_coordinator.log` lines for `process_message`/`send_reply` include `run_id=<id or ->`; `deterministic_fetch` logs one line per search query and per scraped URL (`op=search|scrape`, `outcome=ok|empty`) in addition to the existing aggregate line.

- [ ] **Step 1: Write the failing test**

Create `workspace/network_coordinator/tests/test_events.py` (mirrors the tmp-root fixture style used in `system/scripts/tests/test_orchestrator.py`):

```python
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))
import daemon


def test_deterministic_fetch_logs_per_query_and_per_url(caplog):
    """Each search query and each scrape URL gets its own log line with run_id."""
    with patch.object(daemon, "firecrawl_search", return_value=[
        {"url": "https://a.example", "title": "A", "markdown": "content-a"},
    ]) as mock_search, patch.object(daemon, "firecrawl_scrape", return_value="content-b") as mock_scrape:
        body = "SEARCH_QUERIES:\nsite:example.com widgets\nSCRAPE_URLS:\nhttps://b.example\n"
        with caplog.at_level("INFO", logger="network_coordinator"):
            result = daemon.deterministic_fetch(body, run_id="run-xyz", msg_id="msg-1")

    assert result is not None
    assert mock_search.called and mock_scrape.called
    messages = [r.message for r in caplog.records]
    assert any("run_id=run-xyz" in m and "op=search" in m and "outcome=ok" in m for m in messages)
    assert any("run_id=run-xyz" in m and "op=scrape" in m and "outcome=ok" in m and "https://b.example" in m for m in messages)


def test_deterministic_fetch_defaults_run_id_when_absent(caplog):
    """run_id defaults to '' -> logged as '-' when the caller omits it."""
    with patch.object(daemon, "firecrawl_search", return_value=[]), \
         patch.object(daemon, "firecrawl_scrape", return_value=None):
        body = "SCRAPE_URLS:\nhttps://c.example\n"
        with caplog.at_level("INFO", logger="network_coordinator"):
            daemon.deterministic_fetch(body)

    messages = [r.message for r in caplog.records]
    assert any("run_id=-" in m and "op=scrape" in m and "outcome=empty" in m for m in messages)


def test_send_reply_includes_run_id_in_reply_and_log(tmp_path, caplog):
    """send_reply echoes run_id into the reply message body and the log line."""
    with patch.object(daemon, "BUS_DIR", tmp_path):
        request_msg = {"id": "req-1", "subject": "Test"}
        with caplog.at_level("INFO", logger="network_coordinator"):
            daemon.send_reply("agent.a", request_msg, "the answer", run_id="run-xyz")

        import json
        inbox = tmp_path / "agent.a" / "inbox"
        files = list(inbox.glob("*.json"))
        assert len(files) == 1
        reply = json.loads(files[0].read_text())
        assert reply["run_id"] == "run-xyz"

    assert any("run_id=run-xyz" in r.message for r in caplog.records)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python3 -m pytest workspace/network_coordinator/tests/test_events.py -v`
Expected: FAIL — `deterministic_fetch()` and `send_reply()` don't accept `run_id`/`msg_id` keyword args yet (`TypeError`).

- [ ] **Step 3: Implement in `daemon.py`**

Replace `send_reply` (`daemon.py:220-238`):

```python
def send_reply(originator_id: str, request_msg: dict, response_body: str, run_id: str = ""):
    """Send a reply back to the originating agent."""
    reply = {
        "id": f"re-{request_msg['id']}-{int(time.time())}",
        "from": "system.network_coordinator",
        "to": originator_id,
        "subject": f"Re: {request_msg.get('subject', 'Request')}",
        "body": response_body,
        "thread": request_msg.get("id"),
        "type": "memo",
        "ts": datetime.now().isoformat(),
    }
    if run_id:
        reply["run_id"] = run_id

    # Write to originating agent's inbox
    agent_inbox = BUS_DIR / originator_id / "inbox"
    agent_inbox.mkdir(parents=True, exist_ok=True)
    reply_path = agent_inbox / f"{reply['id']}.json"
    reply_path.write_text(json.dumps(reply, indent=2))
    log.info(f"Reply sent to {originator_id}: {reply['id']} run_id={run_id or '-'}")
```

Replace `deterministic_fetch` (`daemon.py:419-456`):

```python
def deterministic_fetch(request_body: str, run_id: str = "", msg_id: str = "") -> str:
    """Deterministic lane: the requester pins exact queries/URLs; no LLM anywhere.

    Body convention (either or both sections, one item per line):
        SEARCH_QUERIES:
        site:reddit.com/r/Edmonton EV charger
        SCRAPE_URLS:
        https://www.kijiji.ca/b-edmonton/ev-charger/k0l1700203

    Returns per-source markdown blocks with URLs, or None if nothing fetched
    (caller replies FETCH_FAILED — never a model-only fallback, which would
    hallucinate sources)."""
    queries, urls, section = [], [], None
    for line in request_body.splitlines():
        line = line.strip()
        if line == "SEARCH_QUERIES:":
            section = queries
        elif line == "SCRAPE_URLS:":
            section = urls
        elif not line:
            section = None
        elif section is not None:
            section.append(line)
    urls = [u for u in urls if u.startswith("https://") or u.startswith("http://")]

    rid = run_id or "-"
    blocks = []
    for query in queries[:MAX_SEARCH_QUERIES]:
        results = firecrawl_search(query)
        n_with_content = sum(1 for src in results if src["markdown"])
        log.info(
            f"fetch run_id={rid} msg_id={msg_id or '-'} op=search "
            f"outcome={'ok' if n_with_content else 'empty'} "
            f"query={query[:80]!r} results={n_with_content}"
        )
        for src in results:
            if src["markdown"]:
                blocks.append(f"=== {src['url']} ===\n{src['markdown'][:CHARS_PER_SOURCE]}")
    for url in urls[:MAX_SCRAPE_URLS]:
        markdown = firecrawl_scrape(url)
        log.info(
            f"fetch run_id={rid} msg_id={msg_id or '-'} op=scrape "
            f"outcome={'ok' if markdown else 'empty'} url={url}"
        )
        if markdown:
            blocks.append(f"=== {url} ===\n{markdown[:CHARS_PER_SCRAPE]}")
    if not blocks:
        return None
    log.info(f"Deterministic fetch: {len(queries)} queries + {len(urls)} urls -> {len(blocks)} blocks")
    return "\n\n".join(blocks)
```

In `process_message` (`daemon.py:697-776`), thread the message's `run_id` through:

1. After line 717 (`request_body = msg.get("body", "")`), add:
   ```python
       run_id = msg.get("run_id", "")
   ```
2. Replace line 719:
   ```python
       log.info(f"Processing request from {from_agent} ({msg_id}) run_id={run_id or '-'}: {request_body[:80]}")
   ```
3. Replace the deterministic-fetch branch (lines 736-743):
   ```python
       if FIRECRAWL_API_KEY and ("SEARCH_QUERIES:" in request_body or "SCRAPE_URLS:" in request_body):
           result = deterministic_fetch(request_body, run_id=run_id, msg_id=msg_id)
           if result is None:
               log.warning(f"Deterministic fetch got no pages for {msg_id}")
               result = "FETCH_FAILED: no pages retrieved for the pinned queries/URLs."
           send_reply(from_agent, msg, result, run_id=run_id)
           move_to_processed(msg_path)
           return True
   ```
4. Replace line 761-762 (the general-lane reply):
   ```python
       if result:
           send_reply(from_agent, msg, result, run_id=run_id)
   ```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python3 -m pytest workspace/network_coordinator/tests/test_events.py -v`
Expected: all tests PASS.

Also run the existing daemon test suite if one exists to confirm no regression: `/opt/hermes/venv/bin/python3 -m pytest workspace/network_coordinator/ -v` (if this directory has other test files, they must still pass unchanged).

- [ ] **Step 5: Commit**

```bash
git add workspace/network_coordinator/daemon.py workspace/network_coordinator/tests/test_events.py
git commit -m "feat(events): Ren daemon threads run_id through fetch/reply, logs per-query/per-URL outcomes"
```

---

### Task 4: Vera mints and propagates `run_id` at launch

**Files:**
- Modify: `system/scripts/orchestrator.py:1-9` (imports), `:536-554` (`trigger_script` branch of `act`)
- Test: `system/scripts/tests/test_orchestrator.py` (extend existing file)

**Interfaces:**
- Consumes: nothing new.
- Produces: every `trigger_script` launch gets `AOS_RUN_ID` (fresh UUID) and `AOS_AGENT_ID` (`action.params["agent"]`) in the subprocess env, so the launched script's `common.sh` (Task 1) picks them up instead of self-minting.

- [ ] **Step 1: Write the failing test**

Add to `system/scripts/tests/test_orchestrator.py` (follow the file's existing `make_os_root(tmp_path)` fixture and `patch` style visible at the top):

```python
def test_trigger_script_passes_run_id_and_agent_id_in_env(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="test_rule", action_type="trigger_script",
        params={"script": "system/scripts/does_not_run.sh", "agent": "career.priya"},
        reason="test",
    )
    state = orch.SystemState(
        agents={}, vector_index_age_hours=None, pending_registration_nonempty=False,
        audit_last_run=None, current_time=0, vera_state={},
    )
    captured_env = {}

    class FakeProc:
        pid = 4242

    def fake_popen(argv, env=None, **kwargs):
        captured_env.update(env or {})
        return FakeProc()

    with patch("orchestrator.subprocess.Popen", side_effect=fake_popen):
        orch.act([action], state, root)

    assert "AOS_RUN_ID" in captured_env and len(captured_env["AOS_RUN_ID"]) > 0
    assert captured_env["AOS_AGENT_ID"] == "career.priya"


def test_trigger_script_mints_a_fresh_run_id_each_call(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="test_rule", action_type="trigger_script",
        params={"script": "system/scripts/does_not_run.sh", "agent": "career.priya"},
        reason="test",
    )
    state = orch.SystemState(
        agents={}, vector_index_age_hours=None, pending_registration_nonempty=False,
        audit_last_run=None, current_time=0, vera_state={},
    )
    seen_run_ids = []

    class FakeProc:
        pid = 1

    def fake_popen(argv, env=None, **kwargs):
        seen_run_ids.append(env["AOS_RUN_ID"])
        return FakeProc()

    with patch("orchestrator.subprocess.Popen", side_effect=fake_popen):
        orch.act([action], state, root)
        orch.act([action], state, root)

    assert len(seen_run_ids) == 2
    assert seen_run_ids[0] != seen_run_ids[1]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_orchestrator.py -k run_id -v`
Expected: FAIL — `AssertionError: assert 'AOS_RUN_ID' in {...}` (current env dict has no such key).

- [ ] **Step 3: Implement in `orchestrator.py`**

Add `uuid` to the import line at `orchestrator.py:5`:

```python
import json, os, shlex, subprocess, sys, tempfile, time, logging, uuid, yaml
```

Replace the `trigger_script` branch (`orchestrator.py:536-554`):

```python
        elif action.action_type == "trigger_script":
            script = action.params["script"]
            agent_id = action.params.get("agent", "unknown")
            run_id = str(uuid.uuid4())
            log.info(f"{LOG_TAG} Triggering {agent_id} via {script} (run_id={run_id})")
            argv = shlex.split(script)
            if not os.path.isabs(argv[0]):
                # rules.yaml/PROJECT.yaml paths may be OS_ROOT-relative
                argv[0] = os.path.join(os_root, argv[0])
            try:
                proc = subprocess.Popen(
                    argv,
                    env={
                        **os.environ,
                        "HERMES_HOME": "/opt/data",
                        "OS_ROOT": os_root,
                        "AOS_RUN_ID": run_id,
                        "AOS_AGENT_ID": agent_id,
                    },
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                log.info(f"{LOG_TAG} {agent_id} launched in background (pid={proc.pid}, run_id={run_id})")
            except OSError as e:
                log.error(f"{LOG_TAG} trigger_script {agent_id} failed: {e}")
                continue
            if action.throttle_minutes > 0:
                vera_state.setdefault("throttle", {})[action.params.get("agent", action.id)] = time.time()
            _increment_daily_trigger(action.id, vera_state)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_orchestrator.py -v`
Expected: all tests PASS (full file, to confirm no regression on the existing suite).

- [ ] **Step 5: Commit**

```bash
git add system/scripts/orchestrator.py system/scripts/tests/test_orchestrator.py
git commit -m "feat(events): Vera mints AOS_RUN_ID/AOS_AGENT_ID at trigger_script launch"
```

---

### Task 5: Instrument the two Hermes-calling stragglers

**Files:**
- Modify: `workspace/scripts/career_market_search.sh:119-133`, `workspace/scripts/amazon_storefront.sh:1-40`
- Test: manual run + log inspection (no existing bash test harness covers full scripts; Task 1's `test_common.sh` already covers `emit_event` itself — this task verifies wiring, not the primitive)

**Interfaces:**
- Consumes: `emit_event` (Task 1), sourced via `common.sh`.
- Produces: an `infer` event per Hermes call attempt in both scripts' `events.jsonl` output.

Both scripts bypass `common.sh`'s `hermes_call_with_retry` entirely (each has its own retry/wrapper). Per the Global Constraints, this task does **not** route them through that shared helper — it wraps their *existing* call sites in place, preserving retry/exit behavior exactly.

- [ ] **Step 1: `career_market_search.sh` — wrap the retry loop**

This script already `source`s `common.sh` (`career_market_search.sh:10`), so `emit_event` is already available — no new source line needed here.

Replace the loop at `career_market_search.sh:119-133`:

```bash
# ── Run search (retry up to 3 times) ─────────────────────────────────────────
ALERT_SCRIPT="${OS_ROOT}/system/scripts/send_telegram.sh"
MAX_ATTEMPTS=3
OUTPUT=""
ATTEMPT=0
while [[ $ATTEMPT -lt $MAX_ATTEMPTS ]]; do
  ATTEMPT=$(( ATTEMPT + 1 ))
  echo "$LOG_TAG Calling hermes (attempt $ATTEMPT/$MAX_ATTEMPTS)..."
  INFER_START=$(date +%s)
  if OUTPUT=$(timeout 600 "$HERMES_BIN" chat -Q -q "$PROMPT" -t web -m os-standard \
    2>/tmp/career_search_hermes_err.log); then
    emit_event infer ok "attempt=$ATTEMPT duration_s=$(( $(date +%s) - INFER_START )) chars=${#OUTPUT}"
    break
  fi
  EXIT_CODE=$?
  emit_event infer error "attempt=$ATTEMPT duration_s=$(( $(date +%s) - INFER_START )) exit_code=$EXIT_CODE"
  echo "$LOG_TAG WARN: hermes exited with code $EXIT_CODE on attempt $ATTEMPT" >&2
  cat /tmp/career_search_hermes_err.log >&2
  [[ $ATTEMPT -lt $MAX_ATTEMPTS ]] && sleep 30
done
```

(Only change from the original: `INFER_START` capture, the `emit_event infer ok ...` line inside the `if`, and the `emit_event infer error ...` line after the `EXIT_CODE` assignment. Control flow, timeouts, and the break/sleep behavior are untouched.)

- [ ] **Step 2: `amazon_storefront.sh` — source `common.sh`, instrument `hermes_query`, chain the EXIT trap**

Insert a `source` line after `HERMES_BIN` is set (after `amazon_storefront.sh:12`, before `PROJECT_DIR`):

```bash
export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
PROJECT_DIR="${WORKSPACE}/amazon_storefront"
```

Replace the existing `trap 'rm -rf "$SCRATCH"' EXIT` (`amazon_storefront.sh:24`) — sourcing `common.sh` above already registered its own `EXIT` trap for `run_end`, and this line would silently overwrite it:

```bash
SCRATCH=$(mktemp -d)
trap '_aos_emit_run_end $?; rm -rf "$SCRATCH"' EXIT
```

Replace `hermes_query` (`amazon_storefront.sh:33-40`):

```bash
# ── Hermes runner ─────────────────────────────────────────────────────────────
hermes_query() {
    local mode="$1" prompt="$2"
    local start rc out
    start=$(date +%s)
    if [[ "$mode" == "web" ]]; then
        out=$(HERMES_HOME=/opt/data "$HERMES_BIN" -t web -m openrouter/google/gemini-2.5-flash -z "$prompt") && rc=0 || rc=$?
    else
        out=$(HERMES_HOME=/opt/data "$HERMES_BIN" -m openrouter/google/gemini-2.5-flash -z "$prompt") && rc=0 || rc=$?
    fi
    emit_event infer "$([[ $rc -eq 0 ]] && echo ok || echo error)" \
      "mode=$mode duration_s=$(( $(date +%s) - start )) chars=${#out}"
    printf '%s\n' "$out"
    return "$rc"
}
```

(`cmd && rc=0 || rc=$?` keeps this safe under the script's `set -euo pipefail` — a failing Hermes call no longer aborts *inside* the function before the event is emitted, but still propagates its nonzero `rc` to the caller exactly as the original bare-command form did, so a failure still aborts the script at the call site under `set -e`, matching prior behavior.)

- [ ] **Step 3: Verify by running both scripts once (or their preflight-safe dry paths) and inspecting the event stream**

Run: `bash workspace/scripts/career_market_search.sh` (or trigger via cron/Vera) then:
```bash
tail -20 system/logs/events.jsonl | python3 -c "import json,sys; [print(json.loads(l)) for l in sys.stdin]"
```
Expected: a `run_start` → one or more `infer` events (`agent=career_market_search`) → `run_end` sequence, sharing one `run_id`.

For `amazon_storefront.sh`, confirm the chained trap fires by checking the scratch dir is gone (`ls "$SCRATCH"` fails) AND `events.jsonl` has a trailing `run_end` for that run.

- [ ] **Step 4: Commit**

```bash
git add workspace/scripts/career_market_search.sh workspace/scripts/amazon_storefront.sh
git commit -m "feat(events): emit infer tool-call events from career search and storefront Hermes calls"
```

---

### Task 6: Bridge collector — tail events.jsonl + bus.log, watch product writes, expose `tool_call` SSE + `/api/runs`

**Files:**
- Create: `workspace/mercurial_dashboard/server/events.mjs` (pure, testable logic — mirrors `kanban.mjs`'s pattern of pure functions imported by both the server and tests)
- Modify: `workspace/mercurial_dashboard/server/agentic-bridge.mjs` (imports/constants near `:24-77`, new emit functions near `:177-216`, new watcher/interval wiring near `:1015-1034`, new route dispatch near `:684`)
- Test: `workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs` (new)

**Interfaces:**
- Produces (from `events.mjs`, all pure functions):
  - `parseEventLine(line: string): object | null` — `JSON.parse`, `null` on malformed input.
  - `parseBusLogLine(line: string): object | null` — parses `bus.py`'s tab-delimited format into `{ts, run_id, agent: 'bus', op: 'emit', outcome, detail}`; `null` if the line doesn't match the expected shape.
  - `RunTracker` class — `onEvent(event)` updates internal state on `run_start`/`run_end`; `activeRunFor(agentOrPath, atMs)` returns the most recently started still-open run for attribution; `toJSON()` returns the run history for `/api/runs`.
- Consumes (in `agentic-bridge.mjs`): existing `OS_ROOT`, `broadcast`/`broadcastWithId`, `debounce`, `addWatcher`, `MAX_RING_BUFFER` (all already defined at `agentic-bridge.mjs:45-129`).

- [ ] **Step 1: Write the failing test**

Create `workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseEventLine, parseBusLogLine, RunTracker } from '../../server/events.mjs';

test('parseEventLine parses a valid JSONL line', () => {
  const line = JSON.stringify({
    ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya',
    op: 'infer', outcome: 'ok', detail: 'attempt=1', seq: 2,
  });
  const parsed = parseEventLine(line);
  assert.equal(parsed.run_id, 'r1');
  assert.equal(parsed.op, 'infer');
});

test('parseEventLine returns null for malformed JSON', () => {
  assert.equal(parseEventLine('not json'), null);
  assert.equal(parseEventLine(''), null);
});

test('parseBusLogLine parses the tab-delimited bus.log format with run_id', () => {
  const line = '2026-07-26T07:00:01.580833-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=id=x from=a to=b\trun_id=r2';
  const parsed = parseBusLogLine(line);
  assert.equal(parsed.run_id, 'r2');
  assert.equal(parsed.agent, 'bus');
  assert.equal(parsed.op, 'emit');
  assert.equal(parsed.outcome, 'ok');
});

test('parseBusLogLine returns null when run_id is absent (uninstrumented sender)', () => {
  const line = '2026-07-26T07:00:01.580833-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=id=x';
  assert.equal(parseBusLogLine(line), null);
});

test('RunTracker tracks an open run after run_start and closes it on run_end', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:05-06:00'));
  assert.equal(active, 'r1');

  tracker.onEvent({ ts: '2026-07-26T10:00:10-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_end', outcome: 'ok', seq: 5 });
  const afterEnd = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:11-06:00'));
  assert.equal(afterEnd, null);
});

test('RunTracker picks the most recently started run when multiple are open for the same agent', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  tracker.onEvent({ ts: '2026-07-26T10:00:05-06:00', run_id: 'r2', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:06-06:00'));
  assert.equal(active, 'r2');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs`
Expected: FAIL — `Cannot find module '../../server/events.mjs'`.

- [ ] **Step 3: Implement `server/events.mjs`**

```javascript
/**
 * events.mjs — pure logic for the tool-call event stream. Imported by
 * agentic-bridge.mjs (live SSE collector) and by tests/events/*.test.mjs.
 */

export function parseEventLine(line) {
  if (!line || !line.trim()) return null;
  try {
    const obj = JSON.parse(line);
    if (typeof obj.run_id !== 'string' || typeof obj.op !== 'string') return null;
    return obj;
  } catch {
    return null;
  }
}

// Parses one bus.log line, e.g.:
//   2026-07-26T07:00:01.58-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=...\trun_id=r2
// Returns null when run_id is absent — an uninstrumented sender's bus traffic
// cannot be attributed to a run, so it is not surfaced as a tool_call event.
export function parseBusLogLine(line) {
  if (!line || !line.trim()) return null;
  const parts = line.split('\t');
  if (parts.length < 4) return null;
  const ts = parts[0];
  const fields = {};
  for (const part of parts.slice(1)) {
    const eq = part.indexOf('=');
    if (eq === -1) continue;
    fields[part.slice(0, eq)] = part.slice(eq + 1);
  }
  if (!fields.run_id) return null;
  return {
    ts,
    run_id: fields.run_id,
    agent: 'bus',
    op: 'emit',
    outcome: fields.outcome ?? 'ok',
    detail: fields.detail ?? '',
  };
}

// Tracks open runs (run_start seen, no run_end yet) so a synthetic 'write'
// event (from fs.watch, which knows no run_id) can be attributed to the run
// most likely responsible. Ceiling: fs.watch has no run_id of its own, so
// concurrent runs for the same agent are attributed to the most recently
// started one — accepted per the design's known-ceilings section.
export class RunTracker {
  constructor() {
    this._open = new Map(); // run_id -> { agent, startedAtMs }
  }

  onEvent(event) {
    if (event.op === 'run_start') {
      this._open.set(event.run_id, { agent: event.agent, startedAtMs: Date.parse(event.ts) });
    } else if (event.op === 'run_end') {
      this._open.delete(event.run_id);
    }
  }

  // Most recently started still-open run for this agent, or null.
  activeRunFor(agent, atMs) {
    let best = null;
    for (const [runId, info] of this._open) {
      if (info.agent !== agent) continue;
      if (info.startedAtMs > atMs) continue; // started after the query time
      if (!best || info.startedAtMs > best.startedAtMs) best = { runId, startedAtMs: info.startedAtMs };
    }
    return best ? best.runId : null;
  }

  toJSON() {
    return [...this._open.entries()].map(([runId, info]) => ({ run_id: runId, ...info }));
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs`
Expected: all 6 tests PASS.

- [ ] **Step 5: Wire the collector into `agentic-bridge.mjs`**

Add to the imports (after the existing imports at `agentic-bridge.mjs:38-40`):

```javascript
import { parseEventLine, parseBusLogLine, RunTracker } from './events.mjs';
```

Add new path constants (after `REN_STATE` at `agentic-bridge.mjs:52`):

```javascript
const EVENTS_JSONL = path.join(OS_ROOT, 'system/logs/events.jsonl');
const BUS_LOG      = path.join(OS_ROOT, 'system/logs/bus.log');
```

Add new runtime state (after `logOffset` at `agentic-bridge.mjs:109`):

```javascript
const toolCallRingBuffer = [];   // [{ id, data }] — last MAX_RING_BUFFER tool_call events
let toolCallId       = 0;
let eventsOffset     = 0;        // byte offset into events.jsonl
let busLogOffset     = 0;        // byte offset into bus.log
const runTracker     = new RunTracker();
```

Add the two new tailer functions (after `emitNewLogLines`, before `emitSystemLoad`, i.e. after `agentic-bridge.mjs:209`):

```javascript
// ── events.jsonl tail → tool_call events (run_start/run_end/fetch/infer/write/exec) ──
async function emitToolCallEvents() {
  try {
    const { size } = await fsp.stat(EVENTS_JSONL);
    if (size < eventsOffset) eventsOffset = 0; // rotated
    if (size === eventsOffset) return;
    const fh = await fsp.open(EVENTS_JSONL, 'r');
    const buf = Buffer.alloc(Math.min(size - eventsOffset, 64 * 1024));
    await fh.read(buf, 0, buf.length, eventsOffset);
    await fh.close();
    eventsOffset += buf.length;
    for (const line of buf.toString('utf8').split('\n')) {
      const event = parseEventLine(line);
      if (!event) continue;
      runTracker.onEvent(event);
      const id = ++toolCallId;
      toolCallRingBuffer.push({ id, data: event });
      if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
      broadcastWithId('tool_call', event, id);
    }
  } catch { /* events.jsonl may not exist yet */ }
}

// ── bus.log tail → tool_call 'emit' events (only lines carrying run_id) ─────
async function emitBusLogAsToolCalls() {
  try {
    const { size } = await fsp.stat(BUS_LOG);
    if (size < busLogOffset) busLogOffset = 0; // rotated
    if (size === busLogOffset) return;
    const fh = await fsp.open(BUS_LOG, 'r');
    const buf = Buffer.alloc(Math.min(size - busLogOffset, 64 * 1024));
    await fh.read(buf, 0, buf.length, busLogOffset);
    await fh.close();
    busLogOffset += buf.length;
    for (const line of buf.toString('utf8').split('\n')) {
      const event = parseBusLogLine(line);
      if (!event) continue;
      const id = ++toolCallId;
      toolCallRingBuffer.push({ id, data: event });
      if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
      broadcastWithId('tool_call', event, id);
    }
  } catch { /* bus.log may not exist yet */ }
}

// ── data/ + workspace/ writes → synthetic 'write' tool_call events ──────────
// Ceiling (accepted): attribution is a best-effort time-window match via
// RunTracker, not exact — see events.mjs's RunTracker doc comment.
function emitProductWrite(relPath) {
  const manifestAgent = relPath.split(path.sep)[1] ?? 'unknown'; // data/<project>/... or workspace/<project>/...
  const runId = runTracker.activeRunFor(manifestAgent, Date.now());
  const event = {
    ts: new Date().toISOString(),
    run_id: runId ?? '',
    agent: manifestAgent,
    op: 'write',
    outcome: 'ok',
    detail: `path=${relPath}`,
  };
  if (!event.run_id) return; // no attributable run — don't fabricate a data point
  const id = ++toolCallId;
  toolCallRingBuffer.push({ id, data: event });
  if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
  broadcastWithId('tool_call', event, id);
}
```

Add the `/api/runs` REST handler (after `getRules` — find it near `agentic-bridge.mjs:286-298` — add this function right after it):

```javascript
async function getRuns() {
  return { runs: runTracker.toJSON(), recent_events: toolCallRingBuffer.map((e) => e.data) };
}
```

Register the new route (next to the existing `/api/rules` line at `agentic-bridge.mjs:684`):

```javascript
    if (req.method === 'GET' && url.pathname === '/api/rules')    return send(res, 200, await getRules());
    if (req.method === 'GET' && url.pathname === '/api/runs')     return send(res, 200, await getRuns());
```

Wire the new tailers/watchers into the existing debounce + interval + watcher setup (`agentic-bridge.mjs:1024-1034`):

```javascript
const debouncedState = debounce(emitVeraState, 250);
const debouncedLog   = debounce(emitNewLogLines, 250);
const debouncedEvents = debounce(emitToolCallEvents, 250);
const debouncedBusLog = debounce(emitBusLogAsToolCalls, 250);

addWatcher(path.dirname(VERA_STATE), (_, f) => f === 'state.json' && debouncedState());
addWatcher(path.dirname(VERA_LOG),   (_, f) => f === 'vera.log'   && debouncedLog());
addWatcher(path.dirname(EVENTS_JSONL), (_, f) => f === 'events.jsonl' && debouncedEvents());
addWatcher(path.dirname(BUS_LOG),      (_, f) => f === 'bus.log'      && debouncedBusLog());
addWatcher(path.join(OS_ROOT, 'data'),      (_, f) => f && emitProductWrite(path.join('data', f)));
addWatcher(path.join(OS_ROOT, 'workspace'), (_, f) => f && emitProductWrite(path.join('workspace', f)));

setInterval(emitSystemLoad, 30_000);
setInterval(emitVeraState,  60_000); // heartbeat so "last pass Xm ago" stays fresh

// Initialize log/events offsets to EOF — only stream new lines, not history.
try { logOffset = fs.statSync(VERA_LOG).size; } catch { logOffset = 0; }
try { eventsOffset = fs.statSync(EVENTS_JSONL).size; } catch { eventsOffset = 0; }
try { busLogOffset = fs.statSync(BUS_LOG).size; } catch { busLogOffset = 0; }
```

Also update the `GET /events` doc comment at the top of the file (`agentic-bridge.mjs:12`) and the SSE replay block (`agentic-bridge.mjs:656-679`, which currently only replays `logRingBuffer`) to additionally replay `toolCallRingBuffer` on reconnect, following the exact same pattern already used for `logRingBuffer` at that location.

- [ ] **Step 6: Run the full test suite to verify no regression**

Run: `node --test workspace/mercurial_dashboard/tests/events/*.test.mjs workspace/mercurial_dashboard/tests/kanban/*.test.mjs`
Expected: all tests PASS.

Manual smoke test: start the bridge (`node server/agentic-bridge.mjs`), trigger an instrumented agent run, `curl http://127.0.0.1:8787/api/runs` and confirm the just-run agent appears; `curl -N http://127.0.0.1:8787/events` and confirm `event: tool_call` frames stream during the run.

- [ ] **Step 7: Commit**

```bash
git add workspace/mercurial_dashboard/server/events.mjs workspace/mercurial_dashboard/server/agentic-bridge.mjs workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs
git commit -m "feat(events): bridge collector tails events.jsonl/bus.log, watches product writes, exposes tool_call SSE + /api/runs"
```

---

## Out of scope (tracked, not built here)

- **Phase 2** (live "signal chain" mode on the automation tab, reading the `tool_call` SSE + `/api/runs` this plan produces) and **Phase 3** (drag-to-compose codegen) are separate plans, written once this stream is live and its real shape can inform the canvas design.
- Inference model/token attribution (OmniRoute `call_logs` join) — accepted ceiling per the design doc; not attempted here.
- Retrofitting `run_id` passthrough into every Ren-calling agent's own request-construction code (e.g. `workspace/contracting/agents/scanner/invoke.sh`) — the schema/daemon support it optionally (Tasks 2-3); individual scripts can adopt it opportunistically later.
