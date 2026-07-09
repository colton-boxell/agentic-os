# Architecture — Agentic OS Starter Kit

## Overview

The OS is built around three primitives: a **scheduler** (Vera), a **message bus** (file-based), and **agents** (scripts + structured SOUL.md files). There are no microservices, no message brokers, no persistent daemons — just Python, bash, cron, and the filesystem.

```
┌─────────────────────────────────────────────────────────┐
│                        cron                             │
│            */10 * * * * orchestrator.py                 │
└────────────────────────┬────────────────────────────────┘
                         │ every pass
                         ▼
┌─────────────────────────────────────────────────────────┐
│                      Vera (orchestrator.py)              │
│                                                         │
│  sense() ──► decide() ──► act()                        │
│    │            │           │                           │
│    │     rules.yaml    WORKFLOW_HANDLERS                │
│    │                        │                           │
│    └── manifest.json        ├── trigger_script          │
│    └── log files            ├── hermes_workflow         │
│    └── vera/state.json      └── bus_routing             │
└─────────────────────────────────────────────────────────┘
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
   ┌─────────┐    ┌──────────┐   ┌──────────┐
   │ Agent A │    │ Agent B  │   │  Board   │
   │ inbox/  │    │ inbox/   │   │ inbox/   │
   └────┬────┘    └────┬─────┘   └────┬─────┘
        │              │              │
   invoke.sh     prompt→             board_gateway.sh
   (script)      hermes_lite.py      → Telegram card
        │              │              │
        └──────────────┴──────────────┘
                       │
                  reply memo
                  system/bus/system.vera/inbox/
```

---

## The sense→decide→act loop

Every Vera pass (cron invocation) runs three phases:

**sense()** — reads the filesystem: manifest, agent logs, vera/state.json, vector index age, pending registrations. No LLM calls. Returns a `SystemState` snapshot.

**decide()** — evaluates `system/vera/rules.yaml` against the state snapshot. Each rule has a trigger type and an action type. Returns an ordered list of `Action` objects. No LLM calls.

**act()** — executes each action. Scripts are fired as background subprocesses. Hermes workflows call the inference layer. Bus routing moves messages and invokes agent handlers. Vera state is saved atomically at the end of each pass.

---

## Trigger types

| Type | Fires when |
|---|---|
| `state_age` | A key in vera/state.json is older than `max_age_hours` (or missing) |
| `data_stale` | A file or directory hasn't been modified in `max_age_hours` |
| `log_failure` | An agent has `consecutive` or more consecutive failures in its log |
| `file_nonempty` | A JSON file has a non-empty `projects` or `pending` key |
| `dependency_ready` | An upstream agent succeeded and a target file is stale |
| `flag_newer_than_state` | A flag file is newer than a recorded state timestamp |
| `audit_critical` | An audit report has `**Overall Status: CRITICAL` |

---

## The file bus

Agents communicate via structured JSON files in `system/bus/`. There are no network calls between agents — the bus is the filesystem.

```
system/bus/
├── _open/              ← RFC (open for comment) channel
│   └── processed/
├── board/              ← Board approval queue
│   ├── inbox/
│   ├── processed/
│   └── verdicts/
├── <agent_id>/
│   ├── inbox/          ← Incoming messages
│   └── processed/      ← Handled messages
```

**Message types:** `request` | `learning` | `memo` | `verdict` | `rfc`

**Bus pass** (fires every ~9 minutes via `state_age` trigger):
1. Fresh RFCs in `_open/` → `consult_router.py` delivers copies to relevant agents
2. RFCs past window with no replies → Vera stamps no-objection verdict
3. Board inbox non-empty → `board_gateway.sh` sends Telegram card; timeout check applies safe default (deny)
4. Ordinary inboxes → Vera calls each agent's `invoke` handler (up to 5 per pass)

---

## Agent anatomy

Every agent is a directory under `workspace/` with three required files:

```
workspace/your_agent/
├── SOUL.md        ← Identity, vision, boundaries (PROTECTED sections never auto-edited)
├── GOALS.md       ← "Done when" acceptance criteria
└── PROJECT.yaml   ← Registration manifest (agent_id, capabilities, invoke, data_domain)
```

**invoke** is how Vera activates an agent when a bus message arrives:

- `invoke.script: workspace/your_agent/scripts/invoke.sh` — Vera runs the script with `BUS_MESSAGE` in env
- `invoke.prompt: SOUL.md` — Vera sends the agent's SOUL + the bus message to `hermes_lite.py` and delivers the reply as a memo

---

## Self-improvement guardrails

Agents can auto-promote rules from LEARNINGS.md into their SOUL.md, subject to hard limits:

- `protected_sections.py` — regex enforcement; PROTECTED spans never auto-edited
- `promotion_gate.py` — max 1 promotion per agent per 7 days, ≤15 lines changed
- `ttl_sweep.py` — auto-promoted rules expire after 30 days unless re-earned by log evidence
- `weekly_digest.sh` — Sunday summary of all promotions, expiries, and prunes
- `killswitch.sh` — per-rule kill switch; human can deactivate any rule immediately

Anything touching money, external actions, other agents' domains, or policy requires human approval — no exceptions.

---

## Inference layer

`hermes_lite.py` is the inference shim: a ~60-line OpenRouter wrapper that the bus routing and workflow handlers call. Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` (default: `nvidia/nemotron-3.5-content-safety:free`).

Free-tier models produce adequate output for advisory agents. Paid models require explicit budget approval and are not the default.

---

## Board gateway

The board gateway is the only channel through which agents can reach a human for approval. It sends a formatted card to Telegram and waits. Reply `approve <id>` or `no <id>`. Unanswered cards expire to the safe default (deny) after 48 hours.

No agent publishes, posts, or commits to an external platform without a board verdict.
