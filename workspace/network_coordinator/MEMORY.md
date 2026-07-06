# Ren — Network Coordinator Memory

## Current Status

**Agent:** system.network_coordinator
**Status:** Active — server.py written; pending MCP registration and live API wiring
**API execution:** Simulated (placeholder `_execute` method); real HTTP calls require `API_KEY` + `BASE_URL` env vars
**Log:** `/opt/data/agentic-os-root/system/logs/network_coordinator.log`
**State file:** `/opt/data/agentic-os-root/workspace/network_coordinator/state.json` (auto-created on first queue)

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
