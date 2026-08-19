# Ren — Network Coordinator Memory

## Current Status

**Agent:** devops.network_coordinator
**Status:** Active — server.py written; pending MCP registration and live API wiring
**API execution:** Simulated (placeholder `_execute` method); real HTTP calls require `API_KEY` + `BASE_URL` env vars
**Log:** `/opt/data/agentic-os-root/system/logs/network_coordinator.log`
**State file:** `/opt/data/projects/network_coordinator/state.json` (auto-created on first queue)

---

## Origin Event

**2026-06-28:** OpenRouter monthly budget cap hit. Hermes calls began returning 403 "Budget limit exceeded" starting ~Jun 28 04:00 UTC. All agent scripts using `hermes -z` silently returned exit 0 with no output (the error was swallowed to a session file, not stdout). Vera's `career_priya_stale` rule fired hourly for 14+ hours, re-triggering the script that was already failing. Daily brief and health report also affected. Budget resets Wednesday 2026-07-01.

**Root cause pattern:** No coordination between agents sharing an API budget. Each agent called Hermes independently with paid models (`anthropic/claude-haiku-4-5`) in the same billing window.

**Immediate mitigations applied (2026-06-28 session):**
- `top_roles_today.md` updated with placeholder to silence Priya's stale trigger
- Audit of all cron scripts for paid model usage initiated

---

## Known API Quirks

- `hermes -z` (oneshot mode): in v0.14.0, does NOT print response to stdout on 403/rate-limit errors — swallows to session file, exits 0. Scripts capturing `OUTPUT=$(hermes -z ...)` will silently get empty string.
- `hermes chat -Q -q "..."`: correct programmatic invocation — prints final response to stdout, error details to stderr, exits 1 on API error.
- OpenRouter free models: suffix `:free` (e.g. `nvidia/nemotron-3-ultra-550b-a55b:free`). Any model without `:free` is billed against the monthly cap.

---

## Architecture Notes

- **AGENTIC_MTU:** 500 tokens (~2000 chars per chunk)
- **Backoff:** Exponential 1s→64s, 5 retries, ±10% jitter
- **Queue:** asyncio.PriorityQueue — lower int = higher priority
- **State persistence:** Atomic temp-file + rename to `state.json`
- **Crash recovery:** On startup, all `in_flight` entries in `state.json` are re-enqueued
- **Payload logging limit:** 100 chars per entry (privacy)

---

## Vera Integration

**Rule:** `budget_exceeded_alert` (priority 3) in `system/vera/rules.yaml`
- **Trigger:** `flag_newer_than_state` watching `data/vera/budget_alert_flag`
- **Action:** Telegram alert — "🚨 OpenRouter 403 detected by Ren — check openrouter.ai → Settings → Limits"
- **Throttle:** 360 minutes (6 hours)

**How it works:** When `_execute_with_backoff` catches an exception containing "403", "budget", or "limit exceeded", `_flag_budget_error()` touches `data/vera/budget_alert_flag`. Vera detects the updated mtime on its next pass (≤10 min) and fires the Telegram alert. Re-alerts every 6 hours as long as the flag stays newer than Vera's `last_budget_alert` state key.

---

## Next Steps

1. Wire `_execute()` method to real HTTP endpoint once budget resets (2026-07-01)
2. Consider adding per-agent usage tracking to `get_system_status` output

---

## Incident: stale in-memory daemon silently stopped processing (2026-08-16 → 2026-08-18)

**Symptom:** Daemon (pid 259, started 2026-08-12) kept heartbeating normally
in `network_coordinator.log` but never logged another "Found N pending
message(s)" after 2026-08-16T08:32. Messages (e.g. `engineering.orion`'s
fetch requests) sat in `system/bus/devops.network_coordinator/inbox/`
indefinitely with zero errors.

**Root cause:** Commit `3b782ba` (2026-08-16T21:14, "rename agents to
name-then-role convention") changed `daemon.py`'s hardcoded inbox path from
`system.network_coordinator` to `devops.network_coordinator`. The already-
running process had that path compiled into memory from its 2026-08-12
start and kept polling the old directory. `find_inbox_messages()` returns
`[]` when the directory doesn't exist (no error, no log line) — so the old
directory silently vanishing (nothing else referenced it post-rename) read
as "queue always empty" forever. `watchdog.sh`'s liveness check only asked
"is a process alive," never "is that process running the code currently on
disk" — so a process running four-day-stale bytecode looked perfectly
healthy to every automated check for two full days.

**Fix (2026-08-18):** `watchdog.sh` now compares `daemon.py`'s mtime
against the live process's actual start time (`ps -o lstart=`, not
`/proc/$PID`'s own mtime — that's touched on every stat and is not process
start time). A process older than the file's last edit is treated as
stale, killed (SIGTERM → SIGKILL after 10s), and restarted. Verified: after
the fix, a synthetic bus message queued during the outage was picked up
within 5s of the daemon restarting.

**Generalizes to:** every long-running daemon in this OS. A liveness-only
watchdog (this was the pattern before today) can never catch "alive but
running an outdated build" — only a code-vs-process-start comparison can.
Worth the same fix wherever else a bare `pgrep`/pidfile check guards a
polling daemon.
