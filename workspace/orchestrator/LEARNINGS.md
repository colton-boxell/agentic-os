# Vera — Learnings

*Distilled conclusions that change how Vera operates.*
# Vera — Learnings Log

*Orchestrator: Agentic OS | Initialized: 2026-06*

---

### LEARN-V-001 | 2026-06-28 | FLAGGING
**What happened:** `career_priya_stale` rule had `throttle_minutes: 30` with no daily cap. When Priya failed due to an API budget outage (403), Vera re-triggered the script every 30 minutes for 14+ hours — 80+ trigger cycles, 240+ failed Hermes calls. The throttle prevented back-to-back retries but not sustained daily runaway.
**Root cause:** `throttle_minutes` prevents burst but not sustained daily volume. A budget error (403) is not a transient condition — retrying indefinitely is wasteful and counterproductive.
**Fix applied:** Added `max_daily_triggers` field support to orchestrator. `career_priya_stale` and `career_jordan_ready` capped at 9/day. Counter resets at UTC midnight (DST-safe).
**Rule:** Any rule whose action calls an external API must have `max_daily_triggers` set. `throttle_minutes` alone is insufficient protection against sustained outages.
**Status:** Integrated

### LEARN-V-002 | 2026-06-28 | FLAGGING
**What happened:** `triggers_issued` array in `state.json` had no size cap. The pending_registration + priya_stale cascade grew it to 93 entries in one day. Left unchecked, this would grow indefinitely and eventually make the state file unwieldy.
**Root cause:** Append-only log with no eviction policy.
**Fix applied:** Ring buffer capped at 50 entries (`[-50:]` slice after each append). Live state trimmed from 93 → 50 on 2026-06-29.
**Status:** Integrated

### LEARN-V-003 | 2026-06-28 | POSITIVE
**What happened:** OpenRouter budget hit 403 with no alerting mechanism. The outage ran undetected for 14+ hours. A `budget_exceeded_alert` rule was added using `flag_newer_than_state` trigger — Ren (network_coordinator) touches a flag file on 403 detection; Vera detects the mtime change and fires a Telegram alert within 10 minutes.
**Root cause:** No coupling between API error signals and the orchestration layer.
**Fix applied:** `budget_exceeded_alert` rule (priority 3, throttle 360 min) in rules.yaml. Ren's `_flag_budget_error()` method maintains the flag.
**Status:** Integrated

### LEARN-V-004 | 2026-06-29 | FLAGGING
**What happened:** `vera_workflows.py` `call_hermes()` used `hermes -z`. All five workflow types (`cross_agent_synthesis`, `learnings_implementation`, `failure_diagnosis`, `learnings_routing`, `agent_health_report`) silently swallowed API errors — workflows would "succeed" with an empty result and Vera would mark the state key as updated, preventing re-trigger.
**Root cause:** `-z` flag is broken in Hermes v0.14.0: exits 0 with no stdout on API error.
**Fix applied:** `call_hermes()` updated to `hermes chat -Q -q` — single fix point covers all workflow types.
**Rule:** All Hermes invocations in system scripts must use `chat -Q -q`. Never use `-z` in automated contexts.
**Status:** Integrated
