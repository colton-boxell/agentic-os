---
name: vera-rule-authoring
description: Use whenever adding, editing, or debugging a rule in system/vera/rules.yaml — a new alert, a new scheduled/conditional trigger for an agent, a "why did this fire every 10 minutes forever" or "why did this never fire" report, or any request to have Vera "watch for X and alert/act." Also use when deciding between a Vera rule and a plain cron entry for something conditional (missing file, stale output, an approaching deadline). Covers the exact semantics of every trigger type (data_stale, log_stale, state_age, flag_newer_than_state, file_nonempty, log_failure, audit_critical, dependency_ready) and action type (trigger_script, hermes_workflow, telegram_alert, brief_flag, memory_flag) in system/scripts/orchestrator.py — several of these behave in ways a name alone doesn't suggest (see "Non-obvious semantics" below), and getting them wrong either silently never fires or spams forever.
---

# Vera Rule Authoring

## Why this exists

`system/vera/rules.yaml` has grown to 20+ rules across every department
(secops, sales, chinook, medic, network coordinator...) and the trigger
semantics in `system/scripts/orchestrator.py::evaluate_trigger()` are not
always what the field names imply. Getting a rule wrong doesn't error — it
just silently never fires, or fires every single Vera pass forever. Both
failure modes have happened in this repo already (see Non-obvious semantics
below) and are easy to reintroduce without reading the source first.

## First question: does this even need a Vera rule?

Vera passes run on a schedule (`*/10` during 06:00-14:00, hourly overnight)
and are for **conditional** work — "when X becomes true, do Y." If the work
is purely time-based ("run this every day at 6am"), it's a plain crontab
entry, not a Vera rule — see the existing daily/weekly chinook cron entries
for that pattern. Reach for Vera when the condition isn't just "has enough
time passed" but "did a specific thing happen or fail to happen."

## Trigger type reference

All types live in `evaluate_trigger()`. Read the actual function before
trusting this summary for a new edge case — it's ~110 lines, worth the read.

| Type | Fires when | Key gotcha |
|---|---|---|
| `data_stale` | `path`'s mtime is older than `max_age_hours` | Checks the **path's own mtime**, not "is today's dated file missing." Point it at a directory whose mtime bumps on every new file inside (any file create/delete does this on Linux) to detect "nothing new landed today." Optional `time_window`/`timezone` restricts *when* the check itself runs — use this to avoid firing before the thing it's checking for was even due yet. |
| `log_stale` | No line matching `pattern` appears in the last 64KB of `path` within `max_age_minutes` | Built for heartbeat-style continuous daemons (see `ren_daemon_health`), not one-shot cron scripts — a cron job that only logs once a day will look "stale" the rest of the day by design. For a scheduled deliverable, prefer `data_stale` on the actual output file/dir instead (more precise, checks the real thing you care about). |
| `state_age` | `vera_state[state_key]` is missing, or older than `max_age_hours` | Only fires again once something **writes** `vera_state[state_key]` — almost always a `hermes_workflow` handler calling back into `vera_state` (e.g. `audit_last_processed`). A `trigger_script` or `telegram_alert` action never advances a `state_age` key on its own. |
| `flag_newer_than_state` | `flag` file's mtime is newer than `vera_state[state_key]` | **The state_key is only ever written by a `hermes_workflow` handler that explicitly does so** — `trigger_script` and `telegram_alert` actions never touch it. If nothing ever advances that key, this fires *every single pass* for as long as the flag file exists. That's a feature or a bug depending on intent — see "One-shot vs. persistent nag" below. |
| `file_nonempty` | `path` exists and (if JSON) has a non-empty `projects`/`pending` key, or (if not JSON) is >2 bytes | Silent on missing file (returns false, not an error) — fine for "alert only once something shows up" patterns. |
| `log_failure` | An agent's `consecutive_failures >= consecutive` (default 3) | Reads `SystemState.agents`, built once per pass in `sense()` from each agent's log — not from `rules.yaml` at all. |
| `audit_critical` | `data/audit/SUGGESTIONS.md` contains `**Overall Status: CRITICAL` and (optionally) has sat that way for `min_age_hours` | Global, not per-project — fires for *any* unresolved critical finding. |
| `dependency_ready` | An upstream agent's last run succeeded AND its output is fresher than `target_stale_hours` | For a strict "B only after A succeeds" chain — most cross-step chinook-style pipelines instead use `flag_newer_than_state` with an explicit flag file, which is easier to reason about and test. |

## Non-obvious semantics — read before writing a new rule

**One-shot vs. persistent nag is a deliberate design choice, not an
accident.** Because `flag_newer_than_state`'s `state_key` is never
auto-advanced by `trigger_script`/`telegram_alert` actions, you get to pick:
- **Persistent nag** (fires every pass the underlying condition is still
  true, gated only by `throttle_minutes`): point the trigger at a
  `state_key` name that nothing else in the codebase ever writes to. This is
  the pattern for "keep bugging me until this is actually fixed" alerts —
  `budget_exceeded_alert` and `chinook_linkedin_token_expiring` both do this
  on purpose. The alert self-clears the moment whatever writes the flag file
  stops writing it (or deletes it) once the real condition resolves — design
  the *detector script* to delete its own flag when the problem goes away,
  not Vera.
- **One-shot** (fires once per real event, like an approval): a
  `hermes_workflow` action can advance the state key itself inside its
  handler, or the triggered script can delete the flag file on success (the
  `chinook_approved` rule works this way — `chinook_publish.sh` deletes
  `data/vera/chinook_approval_flag` when it finishes, which is what stops
  the rule from refiring every pass. This was a real bug the first time
  around: forgetting the delete step meant the publish script would have
  refired forever).

**`data_stale` + `time_window` is the pattern for "did today's scheduled
output show up" alerts.** Point `path` at the output directory (not a
specific dated filename — that file won't exist yet on a day it fails to
write, so a `data_stale`/`file_nonempty` check on the exact path would just
see "doesn't exist" and quietly return false instead of alerting). Set
`max_age_hours` to a bit more than one full cycle (e.g. 24h for a daily job)
and a `time_window` comfortably after the job's cron slot, so the check only
runs once the output was actually due — see `chinook_daily_missing` for a
worked example (24h threshold, `08:00-09:00` window, for a job that runs at
06:20).

**Throttling has three independent knobs, not one:**
- `throttle_minutes` — per-agent cooldown between firings (checked via
  `vera_state["throttle"][agent_id]`, an actual timestamp of the last time
  *this* action fired).
- `max_daily_triggers` — a hard cap on how many times a rule can fire in one
  calendar day (UTC), independent of throttle.
- `propose_after_recurrences` — **`telegram_alert` actions only.** Once an
  alert has fired this many times, Vera stops just re-alerting and instead
  opens a kanban proposal card (once per 24h) so a recurring, unresolved
  problem becomes a reviewable task instead of infinite noise. Don't set
  this on `trigger_script`/`hermes_workflow` actions — it's a no-op there.

## Action type reference

| Type | Does | Notes |
|---|---|---|
| `trigger_script` | Runs `script` as a background subprocess (`Popen`, non-blocking) | Env includes `AOS_RUN_ID`/`AOS_AGENT_ID` for log correlation. Relative paths resolve against `os_root`. |
| `hermes_workflow` | Calls a Python handler from `WORKFLOW_HANDLERS` in `vera_workflows.py` | The only action type that can update `vera_state` mid-handler — needed if you want a `state_age`/`flag_newer_than_state` trigger to ever stop firing on its own without an external flag-delete. |
| `telegram_alert` | Sends `message` via `send_telegram.sh` | The only action type `propose_after_recurrences` applies to. |
| `brief_flag` | Appends `message` to `system/vera/brief_flags.json`, read by the next daily brief | Flags are cleared at the *start* of every Vera pass — a flag only survives from one pass to the next brief render, not indefinitely. |
| `memory_flag` | Appends a dated note to `memory/agents/executive.orchestrator.md` | For decisions Vera itself should remember across passes, not for alerting a human. |

## Before shipping a new rule

1. `python3 -c "import yaml; yaml.safe_load(open('system/vera/rules.yaml'))"` — a
   YAML syntax error here silently drops every rule after it, not just the
   broken one.
2. Trace through `evaluate_trigger()` by hand for both the "should fire"
   and "should NOT fire" cases you care about — don't assume from the type
   name.
3. If it's a persistent-nag rule, confirm something actually deletes/clears
   the flag when the underlying problem resolves. If it's one-shot, confirm
   something actually advances the state key or deletes the flag on success
   — otherwise you've built a nag by accident.
4. **Never invoke `orchestrator.py` directly to "test" a rule** —
   `orchestrator.py` has no argparse and no dry-run mode; running it with any
   arguments (even `--help`) executes a full live Vera pass against real
   state (see `reference_vera_ops` memory). To check what a new rule would
   do, trace `evaluate_trigger()` by hand against the real files/state it
   reads, or wait for the next real cron-scheduled pass and read
   `system/vera/state.json` / `system/logs/vera.log` afterward.
