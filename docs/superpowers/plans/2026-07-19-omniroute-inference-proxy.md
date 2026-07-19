# OmniRoute Inference Proxy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run OmniRoute as a loopback proxy behind Hermes so inference fails over across multiple free-tier providers, surviving the single-provider outage class (2026-06-28).

**Architecture:** OmniRoute installs as an npm-global, loopback-bound (`127.0.0.1:20128`) systemd service on the Hermes host. Hermes' `model.base_url` in `/opt/data/config.yaml` is flipped from `openrouter.ai` to the proxy; the `model.default` becomes the logical combo `os-standard`. Structured/JSON call sites opt into a stronger `os-precision` combo. A one-command helper toggles the route for instant rollback.

**Tech Stack:** OmniRoute (npm, Node ≥22), systemd, Bash, Python 3 (existing `hermes_lite.py`), pytest, YAML config.

## Global Constraints

- **Free-tier only** — every provider configured in OmniRoute uses `:free` / documented-free tiers. No paid provider or tier without written approval.
- **Loopback only** — OmniRoute binds `127.0.0.1` (its default); no inbound exposure. It is Ren-exempt inference infrastructure, Hermes is its only client.
- **Version-pinned** — install a pinned OmniRoute version; record it. No auto-update.
- **No telemetry** — OmniRoute is zero-telemetry by default; do not enable proxy/geo-bypass/stealth/compression/memory.
- **Config-of-record** — OmniRoute's live config lives in a SQLite DB under `DATA_DIR`; because that is not human-diffable, provider+combo definitions are mirrored to a versioned reference file (`system/omniroute/combos.md`) so the setup is reproducible.
- **Timezone** — America/Edmonton; the host clock is already local time. No UTC conversion in any cron/systemd timer.
- **Reliability contract preserved** — `docs/AUTOMATIONS.md` §Reliability (`hermes_call_with_retry` → one Telegram alert → previous outputs untouched) must still hold after cutover.

---

### Task 1: Install OmniRoute as a loopback systemd service

**Files:**
- Create: `/etc/systemd/system/omniroute.service`
- Create: `system/omniroute/README.md` (records pinned version, port, DATA_DIR, how to start/stop)

**Interfaces:**
- Produces: a running OpenAI-compatible endpoint at `http://127.0.0.1:20128/v1`; health at `http://127.0.0.1:20128/api/health`.

- [ ] **Step 1: Install the pinned package** (as the `hermes` user)

```bash
sudo -u hermes npm install -g omniroute@latest
# Capture the exact resolved version for pinning:
sudo -u hermes npm ls -g omniroute --depth=0
```
Record the resolved version (e.g. `omniroute@X.Y.Z`) — the service and `system/omniroute/README.md` must pin it.

- [ ] **Step 2: Run doctor once, interactively, to verify the install**

```bash
sudo -u hermes DATA_DIR=/opt/data/.omniroute PORT=20128 REQUIRE_API_KEY=false omniroute doctor
```
Expected: PASS for Node version, better-sqlite3 native dep, port availability, DB health. If Node < 22, install Node 22 LTS first and re-run.

- [ ] **Step 3: Write the systemd unit**

`/etc/systemd/system/omniroute.service`:
```ini
[Unit]
Description=OmniRoute inference proxy (loopback, behind Hermes)
After=network.target

[Service]
Type=simple
User=hermes
Group=hermes
Environment=DATA_DIR=/opt/data/.omniroute
Environment=PORT=20128
Environment=REQUIRE_API_KEY=false
ExecStart=/usr/bin/env omniroute
Restart=on-failure
RestartSec=5
# Loopback-only is OmniRoute's default bind; do not expose externally.

[Install]
WantedBy=multi-user.target
```
Rationale for `REQUIRE_API_KEY=false`: single-tenant, loopback-only host; avoids juggling a second bearer token on the Hermes side. Real provider keys live inside OmniRoute (Task 2), never on the wire to the proxy.

- [ ] **Step 4: Enable and start**

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now omniroute.service
sudo systemctl status omniroute.service --no-pager
```
Expected: `active (running)`.

- [ ] **Step 5: Verify the health endpoint**

```bash
curl -s http://127.0.0.1:20128/api/health
```
Expected: a 200 JSON health response.

- [ ] **Step 6: Commit the unit reference + README**

```bash
git add system/omniroute/README.md
git commit -m "feat(omniroute): loopback systemd service + pinned-version record"
```
(The `/etc/systemd/...` file lives outside the repo; `system/omniroute/README.md` records its exact contents and the pinned version.)

---

### Task 2: Configure providers and the two combos

**Files:**
- Create: `system/omniroute/combos.md` (the reproducible record of provider list + combo step order)

**Interfaces:**
- Consumes: the running service from Task 1.
- Produces: two logical models selectable via the OpenAI `model` field — `os-standard` and `os-precision`.

Config is entered through OmniRoute's dashboard at `http://127.0.0.1:20128/`. On the headless host, reach it over the existing SSH tunnel (see `memory/reference_dashboard_ops.md` for the tunnel pattern) — do **not** open the port publicly.

- [ ] **Step 1: Connect providers** (Dashboard → Providers → Connect → paste key)

Connect, in this order of preference. OpenRouter is mandatory (reuses the existing key from `/opt/hermes/.env`); the rest are added as free-tier keys are obtained — the combos degrade gracefully to whatever is present:
  1. **OpenRouter** — existing key.
  2. **Cerebras** — free tier (~1M tokens/day).
  3. **NVIDIA NIM** — free tier (~40 RPM).
  4. **Cloudflare Workers AI** — free account.
  5. **Groq** — free tier.

- [ ] **Step 2: Create the `os-standard` combo** (Dashboard → Combos → Create Combo)

Name: `os-standard` · Strategy: `priority` (ordered drain). Steps, in order (skip any provider not connected in Step 1):
  1. `openrouter/<current default free model>` — mirror `model.default` from `config.yaml` (`nvidia/nemotron-3-super-120b-a12b:free` at time of writing).
  2. `cloudflare/<free instruct model>`
  3. `groq/<free instruct model>`
  4. `cerebras/<free instruct model>`

- [ ] **Step 3: Create the `os-precision` combo**

Name: `os-precision` · Strategy: `priority`. Steps, in order (strongest free instruct model first):
  1. `openrouter/<strongest free instruct model available>`
  2. `cerebras/<large free model, e.g. qwen3-235b class>`
  3. `nvidia/<large free instruct model>`

- [ ] **Step 4: Record the exact combo definitions**

Write `system/omniroute/combos.md` capturing: each provider connected, and each combo's ordered `provider/model` steps and strategy — copied verbatim from the dashboard. This file is the reproducible source of truth (the live config is opaque SQLite).

- [ ] **Step 5: Verify both combos resolve**

```bash
sudo -u hermes DATA_DIR=/opt/data/.omniroute omniroute models list | grep -E "os-standard|os-precision"
for m in os-standard os-precision; do
  echo "== $m =="
  curl -s http://127.0.0.1:20128/v1/chat/completions \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"$m\",\"messages\":[{\"role\":\"user\",\"content\":\"reply with the single word: ok\"}]}" \
    | head -c 400; echo
done
```
Expected: both combos listed; both curls return a non-empty completion containing `ok`.

- [ ] **Step 6: Commit**

```bash
git add system/omniroute/combos.md
git commit -m "feat(omniroute): os-standard + os-precision fallback combos (recorded)"
```

---

### Task 3: Route-toggle helper for one-command cutover/rollback

**Files:**
- Create: `system/scripts/hermes_route.sh`
- Test: `system/scripts/tests/test_hermes_route.sh`

**Interfaces:**
- Produces: `hermes_route.sh {omniroute|direct}` — rewrites the `model:` block in `/opt/data/config.yaml` atomically (temp file + rename), keeping a `.bak`. Idempotent. Prints the resulting `default`/`base_url`.

- [ ] **Step 1: Write the failing test**

`system/scripts/tests/test_hermes_route.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../hermes_route.sh"
tmp="$(mktemp -d)"
cfg="$tmp/config.yaml"
cat > "$cfg" <<'YAML'
model:
  default: nvidia/nemotron-3-super-120b-a12b:free
  provider: openrouter
  base_url: https://openrouter.ai/api/v1
  api_mode: chat_completions
providers: {}
YAML

# Point the script at the fixture via env override.
CONFIG_YAML="$cfg" bash "$SCRIPT" omniroute
grep -q 'default: os-standard' "$cfg"        || { echo "FAIL: default not os-standard"; exit 1; }
grep -q 'base_url: http://127.0.0.1:20128/v1' "$cfg" || { echo "FAIL: base_url not proxy"; exit 1; }

# Rollback restores the original OpenRouter values.
CONFIG_YAML="$cfg" bash "$SCRIPT" direct
grep -q 'default: nvidia/nemotron-3-super-120b-a12b:free' "$cfg" || { echo "FAIL: default not restored"; exit 1; }
grep -q 'base_url: https://openrouter.ai/api/v1' "$cfg"          || { echo "FAIL: base_url not restored"; exit 1; }

# Non-model lines are untouched.
grep -q 'providers: {}' "$cfg" || { echo "FAIL: clobbered unrelated lines"; exit 1; }
echo "PASS"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `bash system/scripts/tests/test_hermes_route.sh`
Expected: FAIL (script does not exist yet).

- [ ] **Step 3: Write the helper**

`system/scripts/hermes_route.sh`:
```bash
#!/usr/bin/env bash
# hermes_route.sh {omniroute|direct}
# Flips the model.default and model.base_url in Hermes' config.yaml.
# omniroute → route through the loopback OmniRoute proxy (os-standard combo)
# direct    → route straight at OpenRouter (rollback)
set -euo pipefail

CONFIG="${CONFIG_YAML:-/opt/data/config.yaml}"
DIRECT_DEFAULT="nvidia/nemotron-3-super-120b-a12b:free"
DIRECT_BASE="https://openrouter.ai/api/v1"
PROXY_DEFAULT="os-standard"
PROXY_BASE="http://127.0.0.1:20128/v1"

mode="${1:-}"
case "$mode" in
  omniroute) new_default="$PROXY_DEFAULT";  new_base="$PROXY_BASE"  ;;
  direct)    new_default="$DIRECT_DEFAULT"; new_base="$DIRECT_BASE" ;;
  *) echo "usage: $0 {omniroute|direct}" >&2; exit 2 ;;
esac

[[ -f "$CONFIG" ]] || { echo "config not found: $CONFIG" >&2; exit 1; }
cp -p "$CONFIG" "${CONFIG}.bak"

tmp="$(mktemp)"
# Only rewrite the two keys inside the top-level model: block (first occurrence).
awk -v nd="$new_default" -v nb="$new_base" '
  $0 ~ /^model:/ { inblk=1 }
  inblk && /^[^[:space:]]/ && $0 !~ /^model:/ { inblk=0 }
  inblk && /^[[:space:]]+default:/ { sub(/default:.*/, "default: " nd); }
  inblk && /^[[:space:]]+base_url:/ { sub(/base_url:.*/, "base_url: " nb); }
  { print }
' "$CONFIG" > "$tmp"
mv "$tmp" "$CONFIG"

echo "routed → $mode"
grep -E '^[[:space:]]+(default|base_url):' "$CONFIG" | head -2
```

- [ ] **Step 4: Run test to verify it passes**

Run: `bash system/scripts/tests/test_hermes_route.sh`
Expected: `PASS`.

- [ ] **Step 5: Commit**

```bash
git add system/scripts/hermes_route.sh system/scripts/tests/test_hermes_route.sh
git commit -m "feat(omniroute): hermes_route.sh cutover/rollback toggle"
```

---

### Task 4: Precision-tier signaling in hermes_lite.py

**Files:**
- Modify: `system/scripts/hermes_lite.py`
- Test: `system/scripts/tests/test_hermes_lite_tier.py`

**Interfaces:**
- Consumes: existing `hermes_lite.py` (`-q "prompt"`).
- Produces: `hermes_lite.py -q "..." --tier {standard|precision}`; `precision` appends `-m os-precision` to the underlying `hermes chat` argv, `standard` (default) leaves argv unchanged.

- [ ] **Step 1: Confirm the hermes CLI accepts a per-call model override**

```bash
/opt/hermes/.venv/bin/hermes chat --help 2>&1 | grep -iE '\-m|--model'
```
Expected: shows a `-m/--model` option. If the flag differs, adjust the constant in Step 3 to match.

- [ ] **Step 2: Write the failing test**

`system/scripts/tests/test_hermes_lite_tier.py`:
```python
import subprocess, sys, os
SCRIPT = os.path.join(os.path.dirname(__file__), "..", "hermes_lite.py")

def _argv_for(tier_args):
    # Dry-run mode prints the argv it WOULD run instead of calling hermes.
    out = subprocess.run(
        [sys.executable, SCRIPT, "-q", "hi", "--print-argv", *tier_args],
        capture_output=True, text=True,
    )
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()

def test_standard_tier_has_no_model_override():
    argv = _argv_for(["--tier", "standard"])
    assert "os-precision" not in argv
    assert "-m" not in argv.split()

def test_precision_tier_adds_model_override():
    argv = _argv_for(["--tier", "precision"])
    assert "-m os-precision" in argv
```

- [ ] **Step 3: Run test to verify it fails**

Run: `python3 -m pytest system/scripts/tests/test_hermes_lite_tier.py -v`
Expected: FAIL (`--tier` / `--print-argv` unknown).

- [ ] **Step 4: Implement the flags**

In `system/scripts/hermes_lite.py`, extend `main()`:
```python
    parser.add_argument("-q", dest="prompt", required=True, help="Prompt text")
    parser.add_argument("--tier", choices=["standard", "precision"],
                        default="standard", help="Model tier (precision → os-precision combo)")
    parser.add_argument("--print-argv", action="store_true",
                        help="Print the hermes argv that would run, then exit 0 (dry run)")
    args = parser.parse_args()

    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    argv = [hermes_bin, "chat", "-Q", "-q", args.prompt]
    if args.tier == "precision":
        argv += ["-m", "os-precision"]

    if args.print_argv:
        print(" ".join(argv))
        return 0

    result = subprocess.run(
        argv,
        capture_output=True, text=True, timeout=300,
        env={**os.environ, "HERMES_HOME": "/opt/data"},
    )
```
(The rest of `main()` — return-code check, `strip_fences`, empty check — is unchanged.)

- [ ] **Step 5: Run test to verify it passes**

Run: `python3 -m pytest system/scripts/tests/test_hermes_lite_tier.py -v`
Expected: PASS (both tests).

- [ ] **Step 6: Commit**

```bash
git add system/scripts/hermes_lite.py system/scripts/tests/test_hermes_lite_tier.py
git commit -m "feat(omniroute): --tier precision flag routes structured calls to os-precision"
```

---

### Task 5: Migrate structured call sites to the precision tier

**Files:**
- Modify: `workspace/contracting/agents/scanner/invoke.sh`
- Modify: `workspace/contracting/agents/rainmaker/invoke.sh`
- Modify: `system/scripts/secops_review.py`

**Interfaces:**
- Consumes: `hermes_lite.py --tier precision` (Task 4).

These are the JSON/structured-output consumers (the class that fails fragilely on weak free models). Narrative consumers stay on the default `standard` tier.

- [ ] **Step 1: Confirm the precise call lines**

```bash
grep -n "hermes_lite" workspace/contracting/agents/scanner/invoke.sh \
  workspace/contracting/agents/rainmaker/invoke.sh system/scripts/secops_review.py
```
Expected: one `hermes_lite.py -q ...` invocation per file.

- [ ] **Step 2: Add `--tier precision` to each structured invocation**

For each `hermes_lite.py -q "..."` call in the three files above, append `--tier precision`. Example (scanner/rainmaker `invoke.sh`):
```bash
# before:  ... hermes_lite.py -q "$PROMPT"
# after:   ... hermes_lite.py -q "$PROMPT" --tier precision
```
For `secops_review.py`, add `"--tier", "precision"` to the argv list that invokes `hermes_lite.py`.

- [ ] **Step 3: Verify the existing structured-output tests still pass**

```bash
python3 -m pytest workspace/contracting/scripts/tests/test_signals.py -v
```
Expected: PASS (these tests use fixtures, so they validate the parsing contract is unchanged).

- [ ] **Step 4: Commit**

```bash
git add workspace/contracting/agents/scanner/invoke.sh \
        workspace/contracting/agents/rainmaker/invoke.sh \
        system/scripts/secops_review.py
git commit -m "feat(omniroute): route structured-output agents to os-precision tier"
```

---

### Task 6: Cutover + end-to-end smoke through Hermes

**Files:**
- Create: `system/scripts/tests/omniroute_smoke.sh`

**Interfaces:**
- Consumes: Tasks 1–3 (service, combos, toggle).

- [ ] **Step 1: Write the smoke script**

`system/scripts/tests/omniroute_smoke.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail
LITE=/opt/data/agentic-os-root/system/scripts/hermes_lite.py
echo "== standard tier =="
python3 "$LITE" -q "Reply with the single word: ok" | tee /dev/stderr | grep -qi ok
echo "== precision tier =="
python3 "$LITE" -q "Reply with the single word: ok" --tier precision | tee /dev/stderr | grep -qi ok
echo "SMOKE PASS"
```

- [ ] **Step 2: Flip Hermes onto OmniRoute**

```bash
bash system/scripts/hermes_route.sh omniroute
```
Expected: prints `routed → omniroute`, `default: os-standard`, `base_url: http://127.0.0.1:20128/v1`.

- [ ] **Step 3: Run the smoke through Hermes**

```bash
bash system/scripts/tests/omniroute_smoke.sh
```
Expected: both tiers return `ok`; ends `SMOKE PASS`. This proves Hermes → OmniRoute → provider works for both combos with no change to Hermes call sites.

- [ ] **Step 4: Commit**

```bash
git add system/scripts/tests/omniroute_smoke.sh
git commit -m "test(omniroute): end-to-end smoke for both tiers through Hermes"
```

---

### Task 7: Failover + rollback drills

**Files:** none (operational verification).

**Interfaces:** Consumes Tasks 1–6.

- [ ] **Step 1: Failover drill — disable the primary provider**

In the OmniRoute dashboard (over the SSH tunnel), temporarily disconnect/disable the **OpenRouter** provider (or, if a second provider is configured, disable OpenRouter only). Then:
```bash
bash system/scripts/tests/omniroute_smoke.sh
```
Expected: still `SMOKE PASS` — the call is served by the next provider in each combo. This is the direct test of the 2026-06-28 outage class.

- [ ] **Step 2: Re-enable OpenRouter**

Reconnect OpenRouter in the dashboard; re-run the smoke; expect `SMOKE PASS`.

- [ ] **Step 3: Exhaustion behavior — confirm the reliability contract**

Temporarily disable **all** providers in `os-standard`, then run a real scheduled script that uses `hermes_call_with_retry` (e.g. `bash workspace/scripts/career_market_search.sh` if safe, or any script that calls Hermes). Expected: script exits non-zero, sends exactly one Telegram alert, and leaves its previous output file untouched — i.e. `docs/AUTOMATIONS.md` §Reliability still holds. Re-enable providers afterward.

- [ ] **Step 4: Rollback drill**

```bash
bash system/scripts/hermes_route.sh direct
python3 system/scripts/hermes_lite.py -q "Reply with the single word: ok" | grep -qi ok && echo "DIRECT PATH OK"
```
Expected: `DIRECT PATH OK` — Hermes works straight against OpenRouter with the proxy bypassed.

- [ ] **Step 5: Return to the OmniRoute route** (the intended steady state)

```bash
bash system/scripts/hermes_route.sh omniroute
```

---

### Task 8: Update invariants, policy, and docs (authorized)

**Files:**
- Modify: `/opt/data/home/.claude/CLAUDE.md`
- Modify: `system/policies/global.md`
- Modify: `docs/AUTOMATIONS.md`

**Interfaces:** none — documentation of the approved amendment.

Colton authorized editing the hard invariants for this change (2026-07-19).

- [ ] **Step 1: Amend the CLAUDE.md network/inference invariant**

In `/opt/data/home/.claude/CLAUDE.md`, update the "Network & inference" bullet and the Hard invariants so they read (semantically):
- Inference routes through Hermes; Hermes may fan out across multiple **free-tier** providers via the loopback OmniRoute proxy. All providers remain free-tier; no paid model without written approval.
- Network egress: **inference** egress runs through the Hermes/OmniRoute layer (loopback, Hermes-only client); all **other** agent-initiated network still routes through Ren.

- [ ] **Step 2: Amend `system/policies/global.md`**

Mirror the same two amendments in the live policy, and add a one-line note that OmniRoute is Ren-exempt inference infrastructure (loopback-only, holds the free-tier provider keys).

- [ ] **Step 3: Note the new inference path in `docs/AUTOMATIONS.md`**

Add a line under Architecture: Hermes routes through the loopback OmniRoute proxy (`os-standard` default, `os-precision` for structured calls); toggle via `system/scripts/hermes_route.sh`. The free-models-per-day 429 behavior now fails over across providers before surfacing as an alert.

- [ ] **Step 4: Commit**

```bash
git add system/policies/global.md docs/AUTOMATIONS.md
git commit -m "docs(policy): amend inference/network invariants for OmniRoute (authorized)"
# ~/.claude/CLAUDE.md is outside the repo; edit in place, it is not committed here.
```

- [ ] **Step 5: Update memory**

Add a memory pointer for the OmniRoute inference path (route toggle, combos file, service name) so future sessions know inference now fans out. Update `MEMORY.md` index.

---

## Self-Review

**Spec coverage:**
- Invariant amendment → Task 8. ✓
- Loopback systemd service, locked-down → Task 1. ✓
- Two tiers + provider shortlist → Task 2 (combos), Task 4 (signaling), Task 5 (call sites). ✓
- Cutover one-line flip + rollback → Task 3 (toggle), Task 6 (cutover), Task 7 (rollback drill). ✓
- Failure behavior preserved → Task 7 Step 3. ✓
- Testing (unit/integration/failover/rollback) → Tasks 3–4 (unit), 6 (integration), 7 (drills). ✓
- Out-of-scope items (compression/stealth/memory) → excluded in Task 1 Step 3 + Global Constraints. ✓

**Placeholder scan:** Provider `model` IDs in Task 2 are intentionally `<current free model>` placeholders because exact free model names drift week to week; the step says to mirror `config.yaml`'s current default and record what was chosen — this is a capture step, not an unfilled requirement.

**Type consistency:** `os-standard` / `os-precision` combo names are used identically in Tasks 2, 3, 4, 6. `hermes_route.sh {omniroute|direct}` argument names match across Tasks 3, 6, 7. `hermes_lite.py --tier {standard|precision}` matches across Tasks 4, 5.
