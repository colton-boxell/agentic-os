---
name: tool-provisioning
description: Build a new tool (standalone script or in-agent capability) for the Agentic OS and wire it up so the right agents can actually use it — editing PROJECT.yaml, running sync_workspace.py, and verifying with architecture_audit.py. Use whenever the user wants to "give an agent a new tool", "build a script and hook it up to X", "add a capability to <agent>", "let <agent> use <thing>", or asks for new automation without saying which files to touch. Also use when a tool already exists but isn't reachable by the agent that needs it — the assignment half of this skill applies even with nothing new to build.
---

# Tool Provisioning

Building a tool and registering it are two different failure modes here, and
skipping either one leaves an agent that can't do what it was just given the
code to do. `system/manifest.json` and `department/<division>/*.yaml` are
**generated** — the source of truth is each project's `PROJECT.yaml`, patched
by the nightly (or manually-triggered) `sync_workspace.py`. Hand-editing the
generated files works until the next sync silently overwrites it.

## Step 1 — Scope the tool

Decide what's actually being built before writing code:

- **Standalone script**, callable by one or more agents via subprocess —
  matches existing patterns (`crm.py`, `sync_workspace.py`). Lives in
  `system/scripts/` if it's OS-wide infrastructure, or
  `workspace/scripts/` if it's project automation invoked from a
  `PROJECT.yaml` `script:` field.
- **In-agent capability** — logic added to a project's own code, exposed as
  a `capabilities:` entry so it shows up in the org chart and other agents
  know it exists.

Check first whether something close already exists — `system/scripts/` and
`workspace/<project>/` for scripts, `capabilities:` lists across
`workspace/**/PROJECT.yaml` for capability names — reuse or extend beats a
near-duplicate.

## Step 2 — Write it, following the house conventions

- Shell scripts source `system/scripts/lib/common.sh` (gives you
  `OS_ROOT`/`WORKSPACE`, `emit_event`, `with_lock`, `hermes_call_with_retry`,
  `telegram_send`). Python scripts follow the style of an existing one in
  `system/scripts/` for logging/error conventions.
- Any external network access goes through Ren (`network_coordinator`) —
  never a direct call from a new script. Any inference call goes through
  Hermes / the OmniRoute proxy, not a direct paid-model API. Free-tier
  models only; no new paid dependency without explicit human approval
  (`GOAL.md` / root `CLAUDE.md` hard invariants).
- If the tool writes data, give it an idempotency strategy up front — you'll
  need to state it as `idempotency_key` in `PROJECT.yaml` if it's scheduled.
- If the tool causes an externally-visible action (posting, sending,
  spending), it falls under `system/policies/global.md` Tier A/B — read that
  file before assuming the tool can fire autonomously. Don't add entries to
  `system/policies/action_allowlist.yaml` yourself; it's Board-owned.

## Step 3 — Find the agents that should get it

Don't guess from the name alone. Cross-reference:

```bash
grep -n "division\|category\|capabilities\|agent_id" system/manifest.json
```

against the tool's actual purpose — a scraping tool matches agents whose
`capabilities` mention discovery/research, a publishing tool matches
`content_publish`-adjacent agents, etc. Prefer matching by what an agent's
existing `capabilities:`/`division` say it *does*, not by loose keyword
overlap with its name. List the candidate agent_ids and, in one line each,
why the tool fits — this is the part worth surfacing to the user even if
you're not stopping to ask permission, since a wrong assignment is a wasted
edit.

## Step 4 — Wire it up in PROJECT.yaml (never manifest.json or department/ directly)

For each target agent, edit its project's `PROJECT.yaml`:

- Standalone script → add an identifier to that agent's `tools:` list.
  Reuse existing identifier conventions where they apply (`hermes_web`,
  `hermes_plain`, `playwright`, `firecrawl`); otherwise pick a clear
  snake_case name for the new one and use it consistently across every
  agent you wire it to.
- In-agent capability → add a snake_case string to that agent's
  `capabilities:` list.
- New agent being introduced for this tool (rare — usually you're
  extending one that already exists): it needs `category`, `division`, and
  `reports_to`, or `consult_router`'s `__division_lead__` resolution finds
  no reviewer and it routes unreviewed.
- If the tool needs a schedule, `schedule:` + `script:` are both required
  together, and `idempotency_key` / `recovery_behavior` / `scale_bound` are
  required whenever both are set — `architecture_audit.py` checks this.

Multi-agent projects use the `agents:` list form — find the right list item,
don't create a new top-level file.

## Step 5 — Sync and verify

```bash
python3 system/scripts/sync_workspace.py            # idempotent — writes department/, patches manifest.json
python3 system/scripts/architecture_audit.py --all  # tenet compliance, incl. idempotency/recovery/scale_bound gates
python3 system/scripts/gen_org.py --check            # only if you touched category/division/reports_to
```

If `architecture_audit.py` reports a new gap tied to your change, fix it
before calling the work done — it writes to
`system/logs/architecture_gaps.jsonl`, which is meant to stay clean, not
accumulate known issues.

## Step 6 — Report

State plainly: what was built, its file path, which agent_ids now carry it
(in `tools:` or `capabilities:`), and the sync/audit output. If a tool
implies external-action authority beyond advisory, flag that it's still
gated by `system/policies/global.md` — registering the tool doesn't grant it
Tier A/B execution rights.
