# Agentic OS — Architecture Tenets

**Version:** 1.0 | **Effective:** 2026-08-14

Read this before creating a new project (`workspace/<name>/PROJECT.yaml`) —
it is the OS-wide sibling to reading a project's own SOUL.md/GOALS.md.
Every requirement below is mechanically checked by
`system/scripts/architecture_audit.py`, at registration
(`sync_workspace.py`, nightly) and on demand (`architecture_audit.py
--project <name>` / `--all`). A failed check does not block registration —
it flags (`system/logs/architecture_gaps.jsonl`) and the tenet-compliance
repair loop (`devops.medic`, via the `self_modify` SecOps gate) attempts to
close it automatically, capped at 3 attempts before escalating to the human
digest. See `docs/superpowers/specs/2026-08-14-architecture-tenets-design.md`
for the full design rationale.

## The six tenets

1. **Idempotent** — any agent with `schedule` + `script` set declares
   `idempotency_key` in its `PROJECT.yaml` record: a short description of
   the dedup/lock strategy its write path uses (a natural key on an
   append-only write, an `flock` on a shared file, etc). A write path that
   can't say what makes rerunning it safe isn't idempotent yet.
2. **Self-healing** — any agent with `schedule` + `script` set declares
   `recovery_behavior`: `retry_safe` (a crashed run can simply be re-run) or
   `resume_from_checkpoint` (it picks up where it left off). No scheduled
   process ships without an answer to "what happens if this crashes
   mid-run?"
3. **Autonomous** — an agent's `manifest.json` authority label is accurate:
   `autonomous_governed`/`autonomous_paper_only` requires the matching gate
   capability (`external_action`, `self_modify_propose`, etc.) actually
   declared in `capabilities`. A label with no matching capability is a
   false claim of autonomy, checked and flagged the same as any other gap.
4. **Scalable** — any agent with `schedule` + `script` set declares
   `scale_bound`: a one-line statement of its own cap (max items per run,
   max requests per day). No loop over a growing or external resource ships
   without a stated ceiling.
5. **Self-improving** — every registered agent has a `learnings` field
   pointing to a `LEARNINGS.md` file that actually exists on disk. The
   promotion path from LEARNINGS.md to SOUL.md (3 validated instances +
   human approval) is unchanged by this document — this only requires the
   file to exist.
6. **Extensible** — a project's `script` path never lives under
   `system/scripts/` (the shared, generic script directory). New capability
   is added by registering a project, not by editing shared code. Exception:
   an agent record may declare `core_agent: true` when it *is* the shared
   machinery itself (e.g. `devops.registrar` running `sync_workspace.py`,
   `devops.archivist` running `ingest_vectors.py`) — the check exists to
   catch new capability bolted onto `system/scripts/` instead of registered
   as its own project, not to flag the OS's own plumbing forever.

## Supporting qualities

- **Observable** — every autonomous action already lands in a structured
  log by construction of the SecOps gate; new autonomous loops must log the
  same way, not invent a separate channel.
- **Cost-aware** — every new autonomous loop declares its own retry/attempt
  bound (see `devops.medic`'s 3-attempt cap) on top of the existing $25/mo
  inference cap and Ren's rate limits.
- **Reversible** — every autonomous change has a defined undo path. Git
  revert covers file changes. External actions (a sent email, a published
  post) have no retraction step today — a known, open gap, not solved by
  this document.
- **Least-privilege by default** — new agents register at `advisory` and
  get promoted, rather than defaulting to whatever authority is convenient.
- **Explainable-on-demand** — any autonomous decision traces back to *why*
  in one hop, via the gate's audit log (`system/logs/secops.log` +
  `system/bus/secops/verdicts/`).

## Self-modification

Today, the only thing that can be autonomously proposed and applied through
the `self_modify` SecOps gate is a single-agent-form `workspace/<project>/
PROJECT.yaml` structural-field append (`idempotency_key`,
`recovery_behavior`, or `scale_bound`), authored exclusively by
`devops.medic` (`secops_review.py` reviews). The gate is designed to extend
to SOUL.md, GOALS.md, agent scripts, and Vera's rules — the bus schema
already carries `soul_edit`/`goals_edit`/`vera_rule_edit` `sub_type` values
for this — but no fixer emits them yet; those files are not currently
self-modifiable. `PROTECTED` markers in SOUL.md (enforced by
`system/scripts/guardrails/protected_sections.py`) still block automated
edits outside this gate, in anticipation of that extension. A human-directed
edit in conversation is unaffected — the gate governs autonomous
self-modification, not the human owner.
