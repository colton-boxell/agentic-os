# Agent Onboarding Template

**Owner:** `devops.registrar`
**Purpose:** Repeatable checklist for registering a new agent into the Agentic OS.

---

## Step 1 — Create the project directory

```
workspace/<project_name>/
  PROJECT.yaml    ← copy from docs/PROJECT_TEMPLATE.yaml, keep one variant
  SOUL.md         ← identity, mission, operating principles
  GOALS.md        ← goal + "done when" block
```

## Step 2 — Fill in PROJECT.yaml

Required per agent:
- `agent_id` — dot-namespaced, globally unique (e.g. `finance.cfo`)
- `name` — human-readable display name
- `soul` — path to SOUL.md relative to project root
- `category` — `business` | `home`
- `division` — kebab-case (e.g. `executive`, `engineering`)
- `reports_to` — agent_id or `board`
- `persona` — display name for ORG.md roster
- `invoke` — either `{ prompt: SOUL.md }` (bus-invoked) or `{ script: /abs/path.sh }` (scheduled)

Bus-invoked agents (no cron): omit `schedule` and `script`.
Scheduled agents: include both `schedule` (5-field cron) and `script` (absolute path).

## Step 3 — Write SOUL.md with PROTECTED markers

The boundaries, authority, and capital section MUST be wrapped in exactly one pair of protected markers:

```markdown
<!-- PROTECTED -->
## Boundaries, Authority, and Capital
...
<!-- /PROTECTED -->
```

Content between markers is enforced by `system/scripts/guardrails/protected_sections.py`.
Do NOT create more than one pair per file.

## Step 4 — Write GOALS.md

Must include a "Done when" block with verifiable, observable success criteria — not "the code runs" but specific outputs, log entries, or manifest states.

## Step 5 — Register

```bash
cd /opt/data/agentic-os-root
python3 system/scripts/sync_workspace.py
python3 system/scripts/gen_org.py
```

Run sync twice. Second run must produce zero churn (idempotent). Verify:
- `system/manifest.json` contains all five org-chart fields for the new agent
- `ORG.md` shows the agent in its division with persona and reporting line

## Step 6 — Persona registry entry

HR Registrar adds a row to the persona roster in ORG.md (via `gen_org.py`) and notes the agent in `memory/agents/devops.registrar.md` LEARNINGS.

## Compliance checklist

- [ ] `PROJECT.yaml` has exactly one variant (delete unused variants)
- [ ] `SOUL.md` has exactly one `<!-- PROTECTED -->` / `<!-- /PROTECTED -->` pair
- [ ] `GOALS.md` has a "Done when" block
- [ ] `agent_id` is unique across all of `system/manifest.json`
- [ ] `category`, `division`, `reports_to`, `persona`, `invoke` all populated
- [ ] No `schedule`/`script` unless the agent actually runs on cron
- [ ] Sync runs clean twice with zero second-run diff
- [ ] `gen_org.py` shows agent in correct division
