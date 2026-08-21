---
name: soul-alignment-audit
description: Use when asked to review, audit, or align this repo's SOUL.md files against GOAL.md and ARCHITECTURE.md — e.g. "check the SOUL.md files are aligned with the goal", "do our agents state their tools and tenets responsibilities", "audit agent identity files", "make sure SOUL.md matches PROJECT.yaml", or after ARCHITECTURE.md's tenets change and existing SOUL.md files need to catch up. Also use proactively whenever a PROJECT.yaml boundary, capability, or status (mothballed/cut/workspace_only) changes and its sibling SOUL.md might now be stale or contradictory — a SOUL.md claiming authority its own PROJECT.yaml boundaries forbid is a real bug, not a style nit, and this skill is what finds and fixes it.
---

# SOUL.md Alignment Audit

## Why this exists

`ARCHITECTURE.md`'s six tenets (idempotent, self-healing, autonomous,
scalable, self-improving, extensible) and each agent's `tools:` list live in
`PROJECT.yaml`/`system/manifest.json` — but a SOUL.md is what a human (or an
agent reasoning about another agent) actually reads to understand who this
agent is and what it's allowed to do. When SOUL.md doesn't restate those
facts explicitly, two failure modes follow: the tenets framework becomes
invisible prose scattered across YAML nobody reads top-to-bottom, and SOUL.md
prose quietly drifts from the registration record that's actually
authoritative. On 2026-08-18 that drift was real, not hypothetical:
`research_synthesis/marketing/social_media/SOUL.md` claimed Alex Reyes could
publish autonomously via the SecOps gate, while its own `PROJECT.yaml`
declared `no_autonomous_publication` and `human_review_required_before_
distribution` — a contradiction of a hard invariant in root `CLAUDE.md`, not
a wording gap. `cto_new/SOUL.md` and `petty_cash/SOUL.md` separately read as
live, active rosters months after their `PROJECT.yaml` recorded them as
mothballed/cut. None of this shows up by reading SOUL.md in isolation — it
only surfaces by diffing SOUL.md's claims against the registration record.

## What "aligned" means — three checks, not one

For every SOUL.md belonging to a currently-registered agent (see the
registry step below for what counts):

1. **Goal alignment** — does it explain, in terms of GOAL.md's actual three
   streams (`website_leads`, `gym_management`, `products`) or — for shared
   infra like Ren/Vera/Medic — in terms of *what breaks for those streams
   without this agent* — why this role exists? A mission statement that
   never touches the real streams or numbers is too abstract to be useful.
2. **An explicit Tools section** — every tool the agent actually has,
   verbatim from `PROJECT.yaml`'s `tools:` field. If `PROJECT.yaml` declares
   no `tools:` field at all (common for pure-advisory agents), say that
   plainly rather than describing tool use narratively. **Never invent a
   tool that isn't in the yaml** — GOAL.md's "never fabricate or infer
   data" invariant applies here as much as anywhere.
3. **An explicit Architecture tenets section** — this agent's place in all
   six tenets, sourced the same way (see the template below).

## Procedure

### 1. Build the registry once, don't re-derive it by hand

`scripts/gather_agent_registry.py` walks every `workspace/**/PROJECT.yaml`
(both the single-agent and multi-agent record shapes) plus
`system/manifest.json`, and emits one JSON record per agent with
`tools`/`capabilities`/`boundaries`/`schedule`/`script`/`idempotency_key`/
`recovery_behavior`/`scale_bound`/`authority`/`division`/`soul_path`, plus an
`in_manifest_json` flag. Run it once at the start of an audit:

```bash
python3 .claude/skills/soul-alignment-audit/scripts/gather_agent_registry.py > /tmp/agent_registry.json
```

This is the single source of truth for the rest of the audit — every claim
you write into a SOUL.md's Tools/Tenets section should trace back to a field
in this output, not to memory or inference. Two things it surfaces for free
that are worth checking before you start editing SOUL.md files at all:

- **`in_manifest_json: false`** on an agent that isn't the kit template
  (`example.agent` under `cto_new/kit/` is expected to be absent — it's
  distributable reference content, not a live agent) means the agent is
  registered in `PROJECT.yaml` but missing from `manifest.json` — a real
  sync gap. Note it in the affected agent's Tenets section (tenet 3 —
  authority can't be verified against a manifest entry that doesn't exist)
  but don't try to fix `manifest.json` yourself as part of this skill; that's
  `agent-roster-changes` territory, flag it and move on.
- **`status: workspace_only` records** have no `agent_id` at all — these are
  either pre-product projects with no agent yet (`gym_management`) or
  projects that folded their only agent into another project's PROJECT.yaml
  (`hr`'s devops.registrar is actually registered under
  `orchestrator/PROJECT.yaml`) or are dashboard/data-domain scaffolding with
  no agent by design (`calendar_sync`, `mercurial_dashboard`, `system`). Read
  the `PROJECT.yaml` comment before assuming a SOUL.md here needs the full
  treatment — see "Special cases" below.

### 2. Before writing anything, hunt for real contradictions

Read each SOUL.md's existing claims about decision authority, publishing
rights, and operating scope *before* touching it, and diff them against that
agent's `boundaries`/`capabilities`/`authority` in the registry. This is the
step that catches things like the Alex Reyes case — a SOUL.md asserting
governed autonomy that the registration record explicitly forbids. When you
find one:

- **`PROJECT.yaml` is authoritative, not SOUL.md.** Reword the SOUL.md to
  match the boundary, don't add a hedge alongside the old claim.
- If the contradiction implies `manifest.json`'s authority label is now
  wrong too (e.g. `autonomous_governed` sitting next to a corrected
  `no_autonomous_publication` claim), say so in your final report — that's a
  registration-level fix outside this skill's scope, not something to
  silently patch.
- Don't soften a real conflict into ambiguity to make the diff smaller. Root
  `CLAUDE.md`'s hard invariant ("No agent output reaches an external
  platform or person without human approval") outranks a SOUL.md's prose
  every time.

### 3. Determine each agent's tenet applicability before writing the section

Tenets 1/2/4 (idempotent, self-healing, scalable) are defined in
`ARCHITECTURE.md` in terms of "any agent with `schedule` + `script` set."
Pure-advisory agents with neither genuinely have nothing to say for those
three — write "N/A — no schedule+script, no autonomous write path" rather
than inventing content to fill the section. For agents that *do* have
`schedule`+`script`:

- If `idempotency_key`/`recovery_behavior`/`scale_bound` are present in the
  registry record, quote them directly — don't paraphrase loosely, the exact
  wording is what a human or `devops.medic` would check against.
- If they're absent (common — most scheduled agents in this OS don't have
  them declared yet), say so plainly: "not yet declared in PROJECT.yaml — an
  open tenet gap, would be picked up by `devops.medic`'s repair loop or
  flagged to `system/logs/architecture_gaps.jsonl`." This is not a rare edge
  case to special-case around — expect most scheduled agents to have this
  gap, and stating it honestly is the entire point of the exercise.

Tenets 3/5/6 (autonomous, self-improving, extensible) apply to every agent
regardless of schedule:

- **Tenet 3**: confirm the `authority` label matches a real declared
  capability (e.g. `gate_tier_a` next to a `tier_a_approval` capability is
  consistent; an authority label with nothing backing it is a false claim of
  autonomy per `ARCHITECTURE.md` §3).
- **Tenet 5**: cite the actual `learnings` path from the registry — verify
  the file exists on disk before citing it (`ls <path>`), don't assume the
  conventional `memory/agents/<agent_id>.learnings.md` location holds for
  every agent (Vera's, for example, lives under `workspace/orchestrator/`).
- **Tenet 6**: one line — new capability for this agent/division comes from
  a `PROJECT.yaml` registration, not an edit to `system/scripts/`.

### 4. Write the two sections

Match each file's existing heading style and tone (a division-lead SOUL.md
reads differently from a named-persona SOUL.md like Alex Reyes or James
Okafor — don't flatten that). Rough shape:

```markdown
## Tools

- `hermes_plain` — text-only inference calls for [what this agent actually uses it for]
- `mcp_stdio` — [likewise]

No `tools:` field is declared in PROJECT.yaml for this agent — capability
list only. Flagged as an open gap.
```

```markdown
## Architecture tenets

This agent's place in the OS's six tenets (see root ARCHITECTURE.md):

- **Idempotent** — N/A, no schedule+script set. *(or, for a scheduled agent:
  quote the idempotency_key, or state the gap)*
- **Self-healing** — ...
- **Autonomous** — authority `advisory`, matching declared capabilities
  [list them]; no capability claims autonomy beyond what's registered.
- **Scalable** — ...
- **Self-improving** — LEARNINGS.md at `<verified path>`.
- **Extensible** — new capability for this agent is added via PROJECT.yaml
  registration, not by editing shared `system/scripts/` code.
```

Keep additions to bullet lists, not essays — the goal is a checkable
reference, not a restatement of the whole SOUL.md's mission.

### 5. Parallelize the actual editing

A full-repo audit touches 15-25 files with no dependencies between them —
this is exactly the shape `superpowers:dispatching-parallel-agents` and
forked subagents are for. Cluster files by division/reporting-line (division
leads together, the orchestrator/infra cluster together, a research/product
cluster, sub-agent clusters) rather than splitting arbitrarily, since agents
in the same cluster usually share tools/schedule shape and a fork can move
through them faster with shared context. Give each fork:

- The exact registry records (from step 1) for its files — don't make the
  fork re-derive them, that's the whole point of gathering the registry once
- Any real contradiction found in step 2 for its files, with explicit
  instruction on how to reword it
- The same never-fabricate rule, repeated explicitly — it's the rule most
  likely to get silently dropped under batching pressure

## Special cases

- **Mothballed / cut projects** (`PROJECT.yaml` `status: workspace_only`
  with a comment like "mothballed"/"cut"/"retired"): don't add Tools/Tenets
  sections to a SOUL.md describing a dead agent — that would dignify stale
  content as current. Add a short, clearly-marked status banner at the top
  instead (mothballed/cut date, not a GOAL.md stream, rest of file kept for
  reference) and leave the body alone.
- **Pre-product / no-agent-yet projects** (`workspace_only`, no mothball
  comment, e.g. a project waiting on a GOALS.md promotion gate): not stale,
  just early. Add one short paragraph noting Tools/Tenets sections will be
  filled in once an agent registers, following the same pattern used
  elsewhere in the OS — don't build out placeholder sections for an agent
  that doesn't exist yet.
- **The kit template** (`workspace/cto_new/kit/**/SOUL.md`): this is
  distributable reference content for kit buyers, not a live agent in this
  org. Judge it as a model of good practice, not against this repo's actual
  numbers/streams — if you touch it at all, keep its mission generic.

## Verification before calling it done

There's no automated check for "does this SOUL.md's prose match its
PROJECT.yaml" — that's exactly the gap this skill fills by hand. What you
can check mechanically after editing:

```bash
# Every Tools/Tenets claim should trace to something in the registry you built in step 1 —
# spot-check a few edited files against it rather than trusting the batch report alone.
git diff --stat -- workspace/*/SOUL.md workspace/*/*/SOUL.md workspace/*/*/*/SOUL.md

# Re-run architecture_audit.py -- this skill doesn't close tenet gaps (it documents them),
# so the gap count shouldn't change. If it does, something you wrote implied a fix that
# isn't real.
python3 system/scripts/architecture_audit.py --all
```

Then hand the diff to the human before committing — SOUL.md edits are
judgment calls about how an agent is described, not a mechanical
transformation, even when every fact in them is grounded in the registry.

## Scope note

This skill is about SOUL.md content specifically: goal alignment, an
explicit tools list, an explicit tenets section, and catching drift against
the agent's own `PROJECT.yaml`. It does not cover orphaned/unregistered
workspace directories, `pending_registration.json` triage, or
`manifest.json` sync gaps as ends in themselves — those surface *during*
this audit (see step 1) and are worth flagging, but fixing them is a
separate concern (`agent-roster-changes` handles renames/cuts; a plain
`rm -rf` and a wait for the next `sync_workspace.py` pass handles orphaned
directories with no PROJECT.yaml at all).
