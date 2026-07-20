# OmniRoute Installation Manual (step-by-step)

Operator runbook for standing up the OmniRoute inference proxy behind Hermes.
Companion to `docs/superpowers/plans/2026-07-19-omniroute-inference-proxy.md`
(the authoritative plan) and `system/omniroute/KEYS_NEEDED.md` (key status).

**What this achieves:** Hermes stops calling OpenRouter directly and instead
calls a loopback OmniRoute proxy that fails over across several free-tier
providers — so a single-provider 429/outage (the 2026-06-28 class) no longer
takes inference down.

**What is already done (repo side, on `master`, commit `fb7e25c`):**
- `system/scripts/hermes_route.sh` — one-command cutover/rollback toggle (Task 3).
- `system/scripts/hermes_lite.py --tier {standard|precision}` flag (Task 4).
- Both have passing tests.

**What YOU do, on the VPS host:** the steps below (plan Tasks 1, 2, then the
cutover-coupled Tasks 5–8). Roughly 30–45 min, most of it in the OmniRoute
dashboard entering keys.

---

## Prerequisite 0 — get the repo-side commits onto the deployed tree

The live tree `/opt/data/agentic-os-root` is currently on another branch
(`chore/grocery-saturday-cron`), which does **not** yet contain `hermes_route.sh`
or the `--tier` flag. Before cutover those files must exist on disk there.

```bash
cd /opt/data/agentic-os-root
git log --oneline -1 master | grep -q fb7e25c && echo "master has the commits"
# Coordinate with any running session on this tree first, then bring in the
# omniroute commits — either merge master into the working branch:
git merge master        # (or: git cherry-pick 812c7a1 fb7e25c)
# Confirm the files are present:
ls system/scripts/hermes_route.sh && \
  python3 system/scripts/hermes_lite.py -q x --print-argv --tier precision
```
Expected last line ends with `... -m os-precision`. Do not proceed until it does.

## Prerequisite 1 — Node ≥ 22 on the Hermes host

OmniRoute requires Node 22+. Check first — this is the most likely surprise:
```bash
node --version
```
If it prints < v22, install Node 22 LTS before anything else (nvm or NodeSource),
then re-check. OmniRoute's `doctor` (Task 1) will also fail loudly if this is wrong.

## Prerequisite 2 — keys are staged

Provider keys are already in `/opt/data/.env` (mode 640 root:hermes), added
2026-07-19: `OPENROUTER_API_KEY` (also in `/opt/hermes/.env`), `CEREBRAS_API_KEY`,
`NVIDIA_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN`.
**Cloudflare still needs `CLOUDFLARE_ACCOUNT_ID`** (dash.cloudflare.com → right
sidebar). Cloudflare is optional — the combos degrade gracefully — so you can
skip it now and add it later. Minimum viable = OpenRouter + Cerebras.

---

## Task 1 — Install OmniRoute as a loopback systemd service

1. Install the package as the `hermes` user and record the exact version:
   ```bash
   sudo -u hermes npm install -g omniroute@latest
   sudo -u hermes npm ls -g omniroute --depth=0   # note the X.Y.Z — you will pin it
   ```
2. Run doctor once to verify the install (Node version, better-sqlite3, port, DB):
   ```bash
   sudo -u hermes DATA_DIR=/opt/data/.omniroute PORT=20128 REQUIRE_API_KEY=false omniroute doctor
   ```
   Expected: all PASS. If Node < 22 → go back to Prerequisite 1.
3. Write the systemd unit `/etc/systemd/system/omniroute.service`:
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
4. Enable and start:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now omniroute.service
   sudo systemctl status omniroute.service --no-pager     # expect: active (running)
   ```
5. Verify health:
   ```bash
   curl -s http://127.0.0.1:20128/api/health              # expect: 200 JSON
   ```
6. Record the pinned version + unit contents in `system/omniroute/README.md`, then:
   ```bash
   git add system/omniroute/README.md
   git commit -m "feat(omniroute): loopback systemd service + pinned-version record"
   ```

## Task 2 — Configure providers and the two combos (dashboard)

The dashboard is at `http://127.0.0.1:20128/`. It is loopback-only — reach it by
**SSH tunnel from your laptop** (do NOT open the port publicly). Tunnel pattern is
in `memory/reference_dashboard_ops.md` / `reference_vps.md`; e.g.:
```bash
ssh -N -L 20128:127.0.0.1:20128 <vps>
```
Then open `http://127.0.0.1:20128/` in your browser.

1. **Providers → Connect → paste key**, in this order (skip any you lack):
   OpenRouter (existing key) → Cerebras → NVIDIA NIM → Cloudflare Workers AI → Groq.
2. **Combos → Create Combo** `os-standard`, strategy `priority` (ordered drain),
   steps in order (skip providers you didn't connect):
   1. `openrouter/nvidia/nemotron-3-super-120b-a12b:free` (mirror `config.yaml` default)
   2. `cloudflare/<free instruct model>`
   3. `groq/<free instruct model>`
   4. `cerebras/<free instruct model>`
3. **Create Combo** `os-precision`, strategy `priority`, strongest free instruct first:
   1. `openrouter/<strongest free instruct model>`
   2. `cerebras/<large free model, qwen3-235b class>`
   3. `nvidia/<large free instruct model>`
4. Record exactly what you chose (verbatim provider/model per step) in
   `system/omniroute/combos.md` — the live config is opaque SQLite, this file is
   the reproducible source of truth. Then commit it.
5. Verify both combos resolve:
   ```bash
   sudo -u hermes DATA_DIR=/opt/data/.omniroute omniroute models list | grep -E "os-standard|os-precision"
   for m in os-standard os-precision; do
     echo "== $m =="
     curl -s http://127.0.0.1:20128/v1/chat/completions -H "Content-Type: application/json" \
       -d "{\"model\":\"$m\",\"messages\":[{\"role\":\"user\",\"content\":\"reply with the single word: ok\"}]}" \
       | head -c 400; echo
   done
   ```
   Expected: both listed; both return a completion containing `ok`.

## Task 5 — Point structured agents at the precision tier (repo commit)

> Do this **only after Task 2** — it references the `os-precision` combo, which
> does not exist until the combo is created. Doing it earlier breaks the three
> structured agents.

Append `--tier precision` to the single `hermes_lite.py -q ...` call in each of:
- `workspace/contracting/agents/scanner/invoke.sh`
- `workspace/contracting/agents/rainmaker/invoke.sh`
- `system/scripts/secops_review.py` (add `"--tier", "precision"` to the argv list)

```bash
grep -n "hermes_lite" workspace/contracting/agents/scanner/invoke.sh \
  workspace/contracting/agents/rainmaker/invoke.sh system/scripts/secops_review.py
# edit each, then confirm the parsing contract is unchanged:
python3 -m pytest workspace/contracting/scripts/tests/test_signals.py -v
git add workspace/contracting/agents/scanner/invoke.sh \
        workspace/contracting/agents/rainmaker/invoke.sh system/scripts/secops_review.py
git commit -m "feat(omniroute): route structured-output agents to os-precision tier"
```

## Task 6 — Cutover + end-to-end smoke through Hermes

1. Flip Hermes onto the proxy:
   ```bash
   bash system/scripts/hermes_route.sh omniroute
   # expect: routed → omniroute / default: os-standard / base_url: http://127.0.0.1:20128/v1
   ```
2. Create `system/scripts/tests/omniroute_smoke.sh` (body in the plan, Task 6 Step 1)
   and run it:
   ```bash
   bash system/scripts/tests/omniroute_smoke.sh    # expect both tiers return ok → SMOKE PASS
   git add system/scripts/tests/omniroute_smoke.sh
   git commit -m "test(omniroute): end-to-end smoke for both tiers through Hermes"
   ```

## Task 7 — Failover + rollback drills (no commits)

1. **Failover:** in the dashboard, disable OpenRouter only, re-run the smoke →
   expect `SMOKE PASS` (served by the next provider). This is the direct test of
   the 2026-06-28 outage class. Re-enable OpenRouter, smoke again.
2. **Exhaustion / reliability contract:** disable *all* `os-standard` providers,
   run a real Hermes-using scheduled script → expect non-zero exit, exactly one
   Telegram alert, previous output untouched (`docs/AUTOMATIONS.md` §Reliability
   still holds). Re-enable providers.
3. **Rollback:**
   ```bash
   bash system/scripts/hermes_route.sh direct
   python3 system/scripts/hermes_lite.py -q "Reply with the single word: ok" | grep -qi ok && echo "DIRECT PATH OK"
   ```
4. **Return to steady state:** `bash system/scripts/hermes_route.sh omniroute`

## Task 8 — Update invariants, policy, docs (authorized 2026-07-19)

Only now — once inference genuinely routes through OmniRoute — make the docs true:
1. `~/.claude/CLAUDE.md` (outside the repo, edit in place): amend the
   "Network & inference" bullet + Hard invariants — inference may fan out across
   **free-tier** providers via the loopback OmniRoute proxy; all providers stay
   free-tier; non-inference egress still goes through Ren.
2. `system/policies/global.md`: mirror the same two amendments; add a line that
   OmniRoute is Ren-exempt inference infrastructure (loopback-only, holds the keys).
3. `docs/AUTOMATIONS.md` Architecture: note Hermes routes through the loopback
   proxy (`os-standard` default, `os-precision` for structured calls), toggle via
   `hermes_route.sh`; 429s now fail over across providers before alerting.
4. Commit `system/policies/global.md` + `docs/AUTOMATIONS.md`; update memory with
   the OmniRoute inference-path pointer.

---

## Rollback at any time

`bash system/scripts/hermes_route.sh direct` restores Hermes → OpenRouter directly
(keeps a `config.yaml.bak`). The service can stay running; nothing routes through it
while `direct`.
