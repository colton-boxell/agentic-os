# Kanban Task-Proposal Emission — Design

**Date:** 2026-07-23
**Status:** Design — approved verbally, spec for review
**Companion to:** [`2026-07-23-kanban-backlog-pipeline-design.md`](./2026-07-23-kanban-backlog-pipeline-design.md)
  (that doc is the consumer: schema, bridge routes, TODO.md write, kanban UI.
  This doc is the producer: how an agent actually emits a proposal.)

## Problem

The backlog pipeline (companion doc) makes the kanban board able to *receive*
a `type: "task_proposal"` bus message and turn it into a reviewable card. But
nothing in the OS emits one today. Every current bus sender builds its
message JSON by hand (a `python3 - <<'PYEOF' ... PYEOF > file` heredoc,
see `workspace/contracting/agents/scanner/invoke.sh`) and calls
`system/scripts/bus.py send <file>`. That pattern works but is easy to get
subtly wrong (id collisions, missing `project`, bad `ts` format) precisely
the kind of thing that should be centralized once rather than re-derived by
every future proposing agent/script.

## Context / feasibility (verified)

- `system/scripts/bus.py` already centralizes `send` (validate + deliver) and
  `validate` (dry-run) as subcommands under one `argparse` parser
  (`bus.py:374-385`). Adding a third subcommand here is the established
  pattern for "make sending easier," not a new convention.
- `_get_known_agent_ids()` requires `to` be a registered manifest agent or
  `"_open"`; `"board"` is already special-cased into that set
  (`bus.py:189-197`), so `to: "board"` needs no manifest change.
- The `ts` field must match a strict ISO-8601-with-offset pattern
  (`schema.json`, enforced by regex in `_validate_message`); every existing
  caller builds this with Python's
  `datetime.datetime.now().astimezone().isoformat()` — reusing that avoids a
  format mismatch.
- `id` has no enforced uniqueness beyond "don't collide with an existing
  filename" (`_message_filename` derives the on-disk name from `id`); every
  existing caller mints a `<slug>-<unix-ts>` id by hand. Centralizing this in
  one function removes a whole class of "two agents proposed in the same
  second with the same id" bugs.
- `from` must be a registered manifest agent id (`_validate_message` doesn't
  check this, but `cmd_send`'s recipient check only validates `to` — sender
  identity is trusted/unchecked at the bus layer today, consistent with
  advisory-authority agents self-reporting who they are). No change needed;
  worth noting as an existing trust boundary, not something this design
  introduces.

## Decision

Add a fourth `bus.py` subcommand, `propose`, that builds a valid
`task_proposal` message and pipes it straight into the existing `cmd_send`
validate+deliver path (no separate script, no new file — this is the
smallest addition that removes the hand-rolled-JSON risk for every future
caller). Existing `send`/`validate`/`list` subcommands are untouched.

```
python3 system/scripts/bus.py propose \
  --from <agent_id> \
  --project <workspace-dirname> \
  --subject "<one-line task text>" \
  [--body "<rationale/context, defaults to empty string>"]
```

- `id` is minted as `propose-<project>-<unix_ts>` (mirrors the existing
  `ctr-scan-$(date +%s)` style convention — greppable, sortable, no
  dependency on a uuid library).
- `to` is hardcoded to `"board"`.
- `type` is hardcoded to `"task_proposal"`.
- `thread` is `null` (root message, matches every other first-contact
  message in the codebase).
- `ts` is generated the same way every existing caller does:
  `datetime.now().astimezone().isoformat()`.
- The assembled dict is validated with the *same* `_validate_message` used
  by `send` (reject on schema error, e.g. empty `--subject`) and then
  delivered via the *same* atomic temp-write + rename `cmd_send` already
  does — `propose` is implemented as "build the dict, reuse
  `_validate_message` + the delivery block," not a parallel code path.
- On success: prints `PROPOSED: <dest path>` (mirrors `send`'s `SENT: ...`)
  and logs via the existing `_log()` helper with action `"propose"`.
- `--from` is required and must be a real manifest agent id (same
  `_get_known_agent_ids()` check `send` already applies to `to`) — this is a
  **new** check versus today's unchecked `from`, added because `propose`
  centralizes message construction that `send` doesn't, so it's a natural
  place to close that gap without touching `send`'s existing behavior. Any
  script that today builds a `task_proposal`-shaped JSON by hand and calls
  `send` directly still works (schema doesn't require `from` to be a known
  agent, only `propose` does — a stricter helper layered over a permissive
  primitive).

## Worked example

An agent/script that wants to propose a task from a shell script (the
existing `invoke.sh` style):

```bash
python3 "${OS_ROOT}/system/scripts/bus.py" propose \
  --from contracting.scanner \
  --project contracting \
  --subject "Draft outreach email for 3 new demand signals in signals/2026-07-23.json" \
  --body "Scanner found 3 unclaimed demand signals with no existing outreach thread; see data/contracting/signals/2026-07-23.json"
```

This lands in `system/bus/board/inbox/`, shows up as a proposal card on the
`contracting` project's Backlog column, and Colton approves/rejects from the
kanban UI per the companion doc.

## Components

### `system/scripts/bus.py` — one new subcommand

- `cmd_propose(args) -> int`: builds the message dict as above, runs it
  through `_validate_message`, checks `--from` against
  `_get_known_agent_ids()`, then re-uses the existing atomic-write-and-log
  block from `cmd_send` (factor the "validate → check recipient → atomic
  write → log → learning-pointer" body of `cmd_send` into a small internal
  `_deliver(msg) -> int` helper called by both `cmd_send` and `cmd_propose`,
  since `cmd_send` reads its message from a file argument while `cmd_propose`
  builds it in-memory — the only real difference between the two paths).
- `argparse` wiring: `p_propose = sub.add_parser("propose", ...)` with
  `--from`, `--project`, `--subject`, `--body` (default `""`) arguments,
  alongside the existing `p_send`/`p_val`/`p_list`.

### Tests

`system/scripts/tests/test_bus.py` (existing file) gets new cases:
- `propose` builds a schema-valid message and delivers it to
  `board/inbox/`.
- `propose` rejects an unknown `--from` agent id.
- `propose` rejects an empty `--subject` (schema minLength violation,
  surfaced the same way `send` surfaces any other schema error).
- Two `propose` calls in the same process/second still produce two distinct
  files (id includes project, so same-project same-second is the only
  remaining collision risk — acceptable, matches the granularity of every
  existing `$(date +%s)`-based id in the codebase; not solved here as it
  isn't solved anywhere else in the bus today).

## Explicitly out of scope (v1)

- No agent is updated to *call* `bus.py propose` automatically as part of
  its normal run (e.g. teaching `storefront.scout` or `system.vera` to
  propose tasks when they notice something). This spec only makes emission
  *possible* and *centralized*; wiring a specific agent's logic to actually
  propose is separate follow-up work, per-agent, once this plumbing exists.
- No rate-limiting / dedup of proposals from the same agent (if an agent
  proposes the same task 10 times across 10 runs, 10 cards show up in
  `board/inbox/` until triaged — the companion doc's duplicate guard only
  fires at *approval* time against the live board, not at proposal time).
  Worth revisiting if a noisy proposer becomes a problem in practice.
