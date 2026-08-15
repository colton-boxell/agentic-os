# Architecture tenets: hardening + gap-filling design

**Date:** 2026-08-14
**Status:** approved (design), pending implementation plan
**Supersedes:** nothing existing; extends v0.3.0 policy work from the same date

## Context

The Agentic OS is meant to embody six tenets — fully autonomous, scalable,
idempotent, self-improving, self-healing, extensible — but until now these
have been stated intent (`CLAUDE.md`) without a mechanism that checks or
enforces them. This mirrors the gap the v0.3.0 policy reform (same day)
closed for external actions: a stated rule with no gate is a rule agents can
silently drift away from. This design closes the equivalent gap for the
system's own architectural foundations.

Two existing mechanisms are extended rather than replaced:
- The project lifecycle already has a "read before you build" step
  (`SOUL.md`/`GOALS.md` before coding) — `ARCHITECTURE.md` becomes the
  OS-wide sibling, read before a project is *created*.
- The SecOps gate (deterministic checks 4a + 4-reviewer LLM panel 4b +
  single-use verdict tokens + audit log), already extended once this day for
  external actions (`content_publish`/`email_send`/`outreach_contact` +
  `consent_basis`), is extended again for a new internal-facing action class:
  `self_modify`.

## Scope decision (explicit, from brainstorming dialogue)

This design is **scoped to tenet-compliance repair**, not general
self-improvement. The existing LEARNINGS.md → 3-validated-instances →
human-promotes-to-SOUL.md loop (already live across ~20 agents) is
**untouched** by this work. Widening the `self_modify` gate to also cover
that loop is a legitimate future direction but is explicitly deferred —
building one new, narrow, well-defined mechanism and proving it before
widening its authority is safer than replacing working infrastructure with
something unproven, in one move, on the same day.

The redundancy in the audit trigger (registration-time *and* on-demand) is
deliberate — per direct instruction, for stability: a single point of
enforcement is a single point of failure.

## The six tenets — concrete, checkable criteria

`ARCHITECTURE.md` states each tenet as a requirement an automated check can
evaluate, not a paragraph of intent:

1. **Idempotent** — every write path (ledger appends, bus messages,
   cron-triggered scripts) is safe to run twice with the same input and
   produces the same end state. Dedup/natural keys on append-only writes,
   `flock` (or equivalent) on any file a cron job touches, no bare
   "increment" without a guard.
2. **Self-healing** — every scheduled process has a declared failure path:
   what happens on a mid-run crash, and does the next run recover cleanly
   rather than continuing a half-write. A project registering a
   `schedule+script` pair must declare a recovery behavior (retry-safe, or
   explicit resume-from-checkpoint).
3. **Autonomous** — every agent's declared authority/boundary
   (`manifest.json`) is *accurate*: an agent claiming `autonomous_governed`
   actually routes its external/self-modifying actions through a gate, not
   just carries the label.
4. **Scalable** — no project hardcodes a resource assumption that breaks
   past current load. Any loop over an external or growing resource states
   an explicit cap or pagination strategy.
5. **Self-improving** — every agent has a `LEARNINGS.md` and a defined
   promotion path (already the pattern for several agents — this makes it a
   hard registration requirement instead of opt-in).
6. **Extensible** — new capability is added by registering a project, not by
   editing shared code. No project-specific logic lives in
   `system/scripts/*` — those stay generic.

## Supporting qualities (second tier, same document)

Surfaced as implicit requirements of the design above, plus natural
next-order failure modes at 100k-reach scale:

- **Observable** — every autonomous action already lands in a structured log
  by construction of the gate reuse; named explicitly so future projects
  don't skip logging because it's not one of the six primary tenets.
- **Cost-aware** — every new autonomous loop declares its own bound (the
  repair loop's 3-attempt cap is the reference example), on top of the
  existing $25/mo inference cap and Ren's rate limits.
- **Reversible** — every autonomous change has a defined undo path. Git
  revert covers file changes; external actions (a sent email, a published
  post) currently have no retraction step — a known, named gap, not solved
  by this design.
- **Least-privilege by default** — new agents register at `advisory` and get
  promoted, rather than defaulting to whatever authority is convenient.
- **Explainable-on-demand** — any autonomous decision traces back to *why*
  in one hop, via the gate's existing audit log.

## Mechanism: audit → flag → repair

### Audit (redundant, two trigger points)

`system/scripts/architecture_audit.py` implements the checks above.
Callable two ways:
- **At registration** — `sync_workspace.py` (nightly 02:00) calls it for
  every new/changed `PROJECT.yaml`.
- **On demand** — `architecture_audit.py --project <name>` or `--all`,
  runnable directly, not only buried in a nightly cron log.

### Flag (never block registration)

Failed checks are written to `system/logs/architecture_gaps.jsonl`:
`{project, tenet, check, detail, first_seen, attempts}`. The project still
registers — `sync_workspace.py` does not block on a failed check — but its
manifest entry gets `tenet_status: gaps_open`, visible on the dashboard/
digest without new UI.

### Repair (self-healing loop)

A new agent, `system.medic` (`manifest.json`: authority
`autonomous_governed`, capability `self_modify_propose`), watches
`architecture_gaps.jsonl` the way Vera watches `rules.yaml` triggers. For
each open gap it drafts a diff to whichever file(s) the specific check
names (`PROJECT.yaml`, `SOUL.md`, `GOALS.md`, an agent script, or
`system/vera/rules.yaml`).

The diff is submitted to the `self_modify` gate (SecOps extension):

- **4a deterministic:** diff touches only the flagged file(s); diff stays
  under a size cap (repair, not rewrite); valid unified diff.
- **4b reviewer panel** (new lenses, same fold logic as the existing
  4-reviewer panel — any deny → denied, any escalate → escalate, all
  approve → applied):
  - `secops.regression` — does the diff break an existing invariant
    elsewhere?
  - `secops.goal_alignment` — does it actually address the flagged gap?
  - `secops.scope` — did it touch only what it needed to?

Approved diffs are applied and committed; the gap record is closed with the
commit hash. Denied/escalated diffs increment `attempts`; after **3
attempts** the gap escalates to the human digest (Telegram/TODO.md) instead
of retrying indefinitely — same safe-default reasoning as the existing
6-hour-timeout-→-deny rule.

**Rollback** is `git revert` on the applied commit — no bespoke rollback
machinery; every repair is a normal, reviewable commit.

## CLAUDE.md change

Remove: *"Never modify SOUL.md, GOALS.md, agent scripts, or Vera's rules
without explicit instruction."*

Replace with a statement of the mechanism that now does that job:

> SOUL.md, GOALS.md, agent scripts, and Vera's rules are self-modifiable —
> autonomous changes flow through the `self_modify` gate (`system.medic` +
> SecOps review), not direct agent edits. A human-directed edit in
> conversation bypasses the gate by design, the same as any other
> human-authorized action — the gate governs *autonomous* self-modification,
> not the human owner.

`PROTECTED` markers in `SOUL.md` (enforced by
`system/scripts/guardrails/protected_sections.py`) are unchanged — they
block *automated* self-edits outside this gate; the gate is now the
sanctioned, audited path around that block, not something to route around
informally.

## Files touched

**New:**
- `ARCHITECTURE.md` (OS root)
- `system/scripts/architecture_audit.py`
- `system/logs/architecture_gaps.jsonl` (created on first flag)
- `agents/system_medic.yaml` + `system.medic` entry in `manifest.json`
- `self_modify` action class in `secops_review.py` + `system/bus/schema.json`

**Modified:**
- `system/scripts/sync_workspace.py` — call audit at registration, flag not
  block, set `tenet_status`
- `docs/PROJECT_TEMPLATE.yaml` — add fields the audit checks (recovery
  behavior, idempotency-key convention)
- `/opt/data/home/.claude/CLAUDE.md` — remove the edit restriction, add the
  gate pointer
- `system/policies/global.md` — bump to v0.4.0, add pointer section to
  `ARCHITECTURE.md`/`self_modify`

## Verification

- `architecture_audit.py --all` against the ~20 currently registered
  projects — this *is* the gap audit; results seed the first real
  `architecture_gaps.jsonl` entries.
- New `secops_review.py` tests: deny-oversized-diff, deny-unscoped-diff,
  approve-scoped-repair, cap-at-3-attempts-then-escalate.
- One end-to-end dry run: hand-craft a synthetic gap, let `system.medic`
  draft a fix, confirm it passes the gate and lands as a commit.
- Full `pytest` suite — no regressions against the same-day v0.3.0 work.

## Explicitly out of scope

Widening `self_modify` to cover the existing LEARNINGS.md promotion loop.
Retraction/undo for already-sent external actions (email/post) — named as a
gap under "Reversible," not solved here. Any change to Ren's scale
constants or the $25/mo inference cap.
