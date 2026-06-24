# Vera — Orchestrator Agent Design
**Date:** 2026-06-24
**Status:** Approved
**Author:** Colton Boxell (via brainstorming session)

---

## Overview

Vera is the orchestrator agent for the agentic OS. She is the first agent with `authority: directive` — she may trigger other agents' scripts autonomously. Every other agent is advisory or bounded (trading.counsel is autonomous within paper capital only). Vera sees the whole board and decides what runs, when, and in what order.

**Character:** Vera (from Latin *veritas* — truth). CEO archetype. Executive, precise, no sentiment. Reads the system as it is, not as it should be. Records rationale for every decision. Voice in MEMORY.md is measured and direct.

**Architecture:** Stateless poller. Each cron invocation executes a single `sense → decide → act` pass and exits. State is carried entirely in files. No daemon, no supervisor — fully portable to a live-boot USB.

---

## 1. Architecture

### Loop

```
[cron tick]
    │
    ▼
sense()       — build SystemState from flag files, log outcomes, data freshness
    │
    ▼
decide()      — evaluate rules.yaml against SystemState; produce ordered ActionList
    │
    ▼
act()         — execute each action (trigger script, call Hermes, write file)
    │
    ▼
log + write state.json + exit
```

### State Files

| File | Purpose |
|---|---|
| `data/<domain>/.last_run` | Per-agent last-run timestamp (written by each agent) |
| `system/logs/<agent>.log` | Agent log — last line parsed for outcome |
| `system/vera/state.json` | Vera's own runtime state: last pass, triggers issued, audit processed timestamp, throttle registry |
| `system/vera/brief_flags.json` | Human-readable flags for daily brief consumption |
| `system/vera/rules.yaml` | Declarative rule registry — all orchestration rules live here |

`state.json` is the critical distinction between Vera and a dumb cron wrapper. It gives her memory of what *she* decided, separate from what agents report about themselves.

### Authority

`authority: directive` — Vera may call `subprocess.run()` on any registered agent script. Every trigger is logged with: `agent_id`, `script`, `reason`, `triggered_at`.

---

## 2. Agent Identity & Files

**Project root:** `/opt/data/projects/orchestrator/`

| File | Purpose |
|---|---|
| `SOUL.md` | System prompt for Hermes calls (LEARNINGS workflow). Defines Vera's role, voice, and decision principles. |
| `MEMORY.md` | Curated log of significant orchestration events and patterns noticed over time. |
| `LEARNINGS.md` | Distilled conclusions that change how Vera operates: refined timing rules, proven dependency chains, observed failure modes. |
| `PROJECT.yaml` | Auto-registration via `sync_workspace.py`. Agent id: `system.vera`. Authority: `directive`. Data domain: `vera`. |

**Runtime directories:**

| Path | Purpose |
|---|---|
| `system/vera/` | Vera's runtime state (state.json, brief_flags.json, rules.yaml) |
| `data/vera/` | Vera's data domain (registered in manifest data_domains) |

---

## 3. System State Snapshot (`sense()`)

On every tick, Vera builds a `SystemState` object from pure file reads — no Hermes call, completes in milliseconds.

**Per-agent state** (for every agent in `manifest.json`):
- Last run timestamp — from `data/<domain>/.last_run` or log tail
- Last run outcome — `success` / `failure` / `unknown` — parsed from final line of `system/logs/<agent>.log`
- Data freshness — age in seconds of the agent's primary output file

**System-level state:**
- Vector index freshness — `memory/vectors/index.db` mtime
- Pending registrations — `system/pending_registration.json`
- Audit flag — `data/audit/.last_run` vs. `state.json` `audit_last_processed`
- Current time and day — for market-hours awareness

**Vera's prior state** — loaded from `system/vera/state.json`:
- What she triggered last pass and when
- Which audit runs she has already processed into LEARNINGS
- Throttle registry — agents that failed recently and should not be re-triggered

---

## 4. Decision Engine (`decide()`)

Rules are declared in `system/vera/rules.yaml` — Vera's core loop evaluates whatever rules are present. New agents and workflows register rules here; Vera's Python never changes for routine extensions.

### Rule Schema

```yaml
rules:
  - id: <unique_string>
    priority: <int, lower = higher priority>
    trigger:
      type: <trigger_type>
      # type-specific fields
    action:
      type: <action_type>
      # type-specific fields
    reason: "<one sentence logged with every trigger>"
    throttle_minutes: <int, optional — skip if agent failed within N min>
```

### Trigger Types

| Type | Fields | Fires when |
|---|---|---|
| `flag_newer_than_state` | `flag`, `state_key` | Flag file mtime > state.json[state_key] |
| `data_stale` | `path`, `max_age_hours`, `time_window`, `timezone` | Output file older than threshold within time window |
| `log_failure` | `agent`, `consecutive` | Agent log shows N consecutive failures |
| `file_nonempty` | `path` | File exists and has content |
| `dependency_ready` | `depends_on`, `target_stale_hours` | Upstream agent succeeded and downstream is stale |

### Action Types

| Type | Fields | Effect |
|---|---|---|
| `trigger_script` | `script`, `agent` | `subprocess.run(script)` — logged with reason |
| `hermes_workflow` | `workflow` | Call named Python handler (Hermes inference) |
| `memory_flag` | `message` | Append to Vera's MEMORY.md |
| `brief_flag` | `message` | Append to `system/vera/brief_flags.json` |

### Initial Rule Set (priority order)

| Priority | ID | Trigger | Action |
|---|---|---|---|
| 1 | `agent_failure` | 3 consecutive log failures | `hermes_workflow: failure_diagnosis` |
| 2 | `audit_learnings` | `data/audit/.last_run` newer than `audit_last_processed` | `hermes_workflow: learnings_routing` |
| 3 | `career_priya_stale` | `top_roles_today.md` >25h stale, after 10:00 MT | `trigger_script: career_market_search.sh` |
| 4 | `career_jordan_ready` | Priya succeeded, Jordan brief missing today | `trigger_script: jordan_market_review.sh` |
| 5 | `vectors_stale` | `memory/vectors/index.db` >7 days | `trigger_script: ingest_vectors.py` |
| 6 | `pending_registration` | `pending_registration.json` non-empty | `brief_flag` |
| 7 | `sync_stale` | `sync_workspace` not run today | `trigger_script: sync_workspace.py` |
| 8 | `cross_agent_synthesis` | Last synthesis >7 days old | `hermes_workflow: cross_agent_synthesis` |
| 9 | `agent_health_report` | Last health report >30 days old | `hermes_workflow: agent_health_report` |

**What Vera never triggers:**
- `trading/run_cycle.sh` — self-managed at 5-min cron, market-hours aware; double-trigger risk
- Any script touching external systems (Telegram, Alpaca) — remain on their own schedules per global policy

**Throttle:** An agent that failed within `throttle_minutes` (default 30) is skipped. Vera logs reason and moves on.

---

## 5. LEARNINGS Workflow (`hermes_workflow: learnings_routing`)

The first agentic workflow Vera executes. Fires when `data/audit/.last_run` is newer than `state.json.audit_last_processed`.

### Steps

1. **Read** `data/audit/SUGGESTIONS.md` + `projects/code_audit/SOUL.md`
2. **Call Hermes** with Vera's `SOUL.md` as system prompt. Prompt instructs:
   - Identify which agents/projects each finding implicates
   - Produce a routing map: `{ agent_id: [distilled finding, ...] }`
   - Max 3 bullet points per agent — distilled, not verbatim
3. **Write** to each implicated agent's `LEARNINGS.md` under a dated provenance header:
   ```markdown
   ## [Vera — 2026-06-24 | Source: code_audit.cass]
   - Float arithmetic on equity calculations lacks Decimal — trading/quant/strategy.py
   - sync_workspace.py error handling swallows path exceptions silently
   ```
4. **Update** `state.json` with `audit_last_processed` timestamp
5. **Append** one-line summary to Vera's `MEMORY.md`
6. **Write** brief flag: "Cass findings routed to N agents — review LEARNINGS"

### Guardrail on `learnings_routing`
- Vera writes only to `LEARNINGS.md` — never `SOUL.md` or any script
- All entries are provenance-marked (`[Vera — date | Source: agent]`) for easy human review and removal
- Global policy: SOUL.md changes require explicit human approval

---

## 6. Failure Diagnosis Workflow (`hermes_workflow: failure_diagnosis`)

Fires when any agent accumulates 3 consecutive failures in its log. Replaces the original `memory_flag` + `brief_flag` action — Vera reasons about the failure rather than just flagging it.

### Steps

1. **Read** the failing agent's log (last 50 lines) + its `SOUL.md` + its `PROJECT.yaml`
2. **Call Hermes** with Vera's `SOUL.md` as system prompt. Prompt instructs:
   - Identify the likely failure mode from the log (missing file, bad path, API timeout, logic error)
   - Cross-reference the agent's SOUL.md to determine if this is an expected edge case or a genuine defect
   - Produce a structured diagnosis: `{ agent_id, failure_mode, likely_cause, recommended_action }`
3. **Write** the diagnosis to Vera's `MEMORY.md` under a dated header:
   ```markdown
   ## [Failure Diagnosis — 2026-06-24 | Agent: career.priya]
   Failure mode: missing output file
   Likely cause: web search returned no results — empty top_roles_today.md not written
   Recommended action: add empty-file guard to career_market_search.sh
   ```
4. **Write** brief flag: "Agent failure diagnosed — [agent_id]: [one-line summary]"
5. **Update** `state.json` throttle registry — do not re-trigger the failing agent for 60 minutes

### Guardrail
Vera diagnoses and flags. She does not modify scripts or SOUL.md. Recommended actions require human implementation.

---

## 7. Cross-Agent Synthesis Workflow (`hermes_workflow: cross_agent_synthesis`)

Fires when `state.json.last_synthesis` is older than 7 days. Surfaces patterns that no single agent can see — Vera is the only agent with visibility across all domains simultaneously.

### Steps

1. **Read** `MEMORY.md` from all active agents (career.*, trading.*, research.synthesis, storefront.scout, code_audit.cass)
2. **Call Hermes** with Vera's `SOUL.md` as system prompt. Prompt instructs:
   - Identify cross-domain correlations, recurring themes, or compounding risks
   - Surface at most 3 findings — only what is genuinely cross-domain and non-obvious
   - Format: `{ finding, agents_implicated, recommended_action }`
3. **Write** findings to `data/vera/synthesis_YYYY-MM-DD.md`:
   ```markdown
   ## Cross-Agent Synthesis — 2026-06-24

   **Finding 1:** Trading drawdown weeks (3 of last 4) align with weeks Priya's search
   returned <5 roles. Possible cause: low-signal market weeks compress both equity
   performance and job posting volume. Career search may be less productive during
   market stress periods.
   Agents: trading.counsel, career.priya
   Recommended: Jordan to note market-week correlation in role prioritisation.

   **Finding 2:** ...
   ```
4. **Append** one-line summary to Vera's `MEMORY.md`
5. **Write** brief flag: "Weekly synthesis complete — N cross-domain findings in data/vera/"
6. **Update** `state.json` with `last_synthesis` timestamp

---

## 8. Agent Health Report Workflow (`hermes_workflow: agent_health_report`)

Fires when `state.json.last_health_report` is older than 30 days. Produces a system-wide health narrative for Colton — a CEO-level summary of how the OS is performing.

### Steps

1. **Read** `LEARNINGS.md` from all active agents + Vera's own `MEMORY.md` + the last 3 synthesis reports from `data/vera/synthesis_*.md`
2. **Call Hermes** with Vera's `SOUL.md` as system prompt. Prompt instructs:
   - Assess each agent: healthy / degrading / needs attention
   - Identify systemic patterns across the OS (not per-agent issues)
   - Recommend 1–3 structural improvements for the next 30 days
   - Tone: executive summary, 400 words max
3. **Write** report to `data/vera/health_report.md` (overwrite — always current):
   ```markdown
   # Agentic OS — Health Report
   **Generated:** 2026-06-24 | **Period:** Last 30 days

   ## System Status: Healthy / Needs Attention / Degraded

   ## Agent Assessments
   [Per-agent one-line status]

   ## Systemic Patterns
   [2–3 cross-agent observations]

   ## Recommendations (Next 30 Days)
   [1–3 concrete structural improvements]
   ```
4. **Append** one-line summary to Vera's `MEMORY.md`
5. **Write** brief flag: "Monthly health report updated — data/vera/health_report.md"
6. **Update** `state.json` with `last_health_report` timestamp

---

## 9. Schedule & Daily Brief Integration

### Cron Entries

```
*/10 6-14 * * *   TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
0 * * * *         TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
```

Two entries: active-hours polling (every 10 min) + overnight heartbeat (top of hour).

### Daily Brief Integration

Vera writes `system/vera/brief_flags.json` on each run:

```json
{
  "flags": [
    "Cass findings routed to 3 agents — review trading/quant, system/scripts LEARNINGS",
    "Priya re-triggered at 11:42 after stale output detected",
    "2 projects in pending_registration.json — PROJECT.yaml needed"
  ],
  "generated_at": "2026-06-24T11:42:00"
}
```

`daily_brief.sh` reads this file and includes a `⚙️ System` section if flags are present and `generated_at` is within the last 24 hours. Flags older than 24h are dropped silently.

---

## 10. Registration

- `PROJECT.yaml` at `/opt/data/projects/orchestrator/PROJECT.yaml` — auto-registers via `sync_workspace.py`
- Manifest agent id: `system.vera`
- Authority: `directive`
- Data domain: `vera` → `data/vera/`
- New `system/vera/` directory for runtime state (outside `data/` — not an agent output domain)
- Scheduler entries: two cron jobs registered in `manifest.json` scheduler

---

## 11. File Summary

```
/opt/data/projects/orchestrator/
    SOUL.md
    MEMORY.md
    LEARNINGS.md
    PROJECT.yaml

/opt/data/projects/scripts/
    orchestrator.sh             ← cron entry point (thin bash wrapper)

/opt/data/agentic-os-root/
    system/vera/
        rules.yaml              ← declarative rule registry
        state.json              ← Vera's runtime state (written each pass)
        brief_flags.json        ← flags consumed by daily_brief.sh
    data/vera/                  ← Vera's data domain
        synthesis_YYYY-MM-DD.md ← weekly cross-agent synthesis reports
        health_report.md        ← monthly health report (always current)
    system/logs/vera.log        ← structured log output
```
