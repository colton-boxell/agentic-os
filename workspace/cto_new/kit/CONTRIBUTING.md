# Contributing — How to Write Agents for the Agentic OS

## The three files every agent needs

### SOUL.md

SOUL.md is the agent's identity document. Vera reads it when invoking the agent via `invoke.prompt`. Write it as if briefing a contractor who will act on your behalf with no further guidance.

**Required sections:**

```markdown
# <AgentName> — Project Soul

## Identity
**Project Name:** <name>
**Mission:** <one sentence — what this agent does and why it matters>
**Stage:** <active | bootstrap | backburner>

## Vision
<2-3 sentences — what the agent produces, for whom, and what success looks like>

<!-- PROTECTED -->
## Boundaries
- <What the agent is explicitly NOT allowed to do>
- <What data domains it may write to>
- <What external actions require human approval>
<!-- /PROTECTED -->

## Operating Principles
1. <Concrete behavioral rule>
2. <Another rule>
```

**The PROTECTED block** is enforced by `protected_sections.py`. Content between `<!-- PROTECTED -->` and `<!-- /PROTECTED -->` is never modified by automated self-improvement. Put hard constraints here.

**Operating Principles** can be auto-improved. Write them as behavioral rules, not aspirations.

---

### GOALS.md

GOALS.md defines what "done" means for this agent. Write a `## Done when` block with measurable, binary criteria.

```markdown
# GOALS — <name>

## Goal
<One paragraph — the outcome this agent is working toward>

## Done when
- [ ] <Measurable criterion 1>
- [ ] <Measurable criterion 2>
- [ ] <First revenue/output event>
```

---

### PROJECT.yaml

PROJECT.yaml is the registration manifest. `sync_workspace.py` reads it and updates `system/manifest.json`.

```yaml
variant: single-agent   # or: multi-agent, workspace_only
project_name: your_agent
description: "Short description for the manifest"
category: business      # or: home
division: engineering   # kebab-case division name
reports_to: board       # or: <division_lead_agent_id>
persona: "Agent Name"

agent_id: your.agent    # dot-separated: division.role
capabilities:
  - capability_one
  - capability_two

boundaries:
  - No external actions without board approval
  - Writes to data/your_agent/ only

tools:
  - filesystem_write

invoke:
  prompt: "SOUL.md"     # OR: script: workspace/your_agent/scripts/invoke.sh

data_domain: data/your_agent/
data_writes:
  - data/your_agent/

# Leave blank if not scheduled:
schedule: ~
script: ~
```

**variant options:**
- `single-agent` — one agent_id, one SOUL.md
- `multi-agent` — multiple agents sharing a workspace; define each in manifest
- `workspace_only` — no agent; just a project directory (for human-only projects)

---

## Self-improvement: LEARNINGS.md

Create `workspace/your_agent/LEARNINGS.md` to enable the learning loop.

Vera's `learnings_routing` workflow writes findings here. The `learnings_implementation` workflow scans for promotable entries and proposes SOUL.md changes.

**Promotion paths:**
1. Tag a bullet `[PROMOTE]` to flag it for immediate review
2. Let the same observation appear in 3+ distinct section blocks — it auto-qualifies

**Limits:** max 1 promotion per agent per 7 days; ≤15 lines changed; 30-day TTL unless re-earned by log evidence.

---

## Rules (system/vera/rules.yaml)

Rules tell Vera when to fire an agent. Each rule has a trigger and an action.

```yaml
- id: your_agent_daily
  priority: 10
  trigger:
    type: data_stale
    path: data/your_agent/
    max_age_hours: 24
    time_window: "08:00-18:00"   # optional: only fire in this window
    timezone: "America/Edmonton"  # optional: defaults to America/Edmonton
  action:
    type: trigger_script
    script: workspace/your_agent/scripts/invoke.sh
    agent: your.agent
  reason: "Daily your_agent run"
  throttle_minutes: 60            # minimum gap between firings
  max_daily_triggers: 1           # optional cap per day
```

**Action types:**
- `trigger_script` — runs a shell script in the background
- `hermes_workflow` — calls a handler in `vera_workflows.py`

**Trigger types:** see `ARCHITECTURE.md`.

---

## Logging conventions

Every agent script must write structured logs to `system/logs/<agent_id>.log`:

```
[<ISO timestamp>] [INFO] [<agent_id>] <message>
[<ISO timestamp>] [ERROR] [<agent_id>] <message>
```

Vera's failure detection scans for `[ERROR]` lines. Three consecutive runs with errors triggers `failure_diagnosis`. Silent failure (exit 0 with no log) is harder to detect — always log something.

---

## Bus message format

Messages must conform to `system/bus/schema.json`. Required fields:

```json
{
  "id": "unique-slug-or-uuid",
  "from": "sender.agent",
  "to": "recipient.agent",
  "subject": "One-line summary",
  "body": "Full message text",
  "thread": null,
  "type": "request",
  "ts": "2026-01-01T12:00:00-07:00"
}
```

Validate before sending: `python3 system/scripts/bus.py validate /path/to/msg.json`
