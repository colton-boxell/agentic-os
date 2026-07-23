# Kanban Backlog Pipeline — Design

**Date:** 2026-07-23
**Status:** Design — approved verbally, spec for review

## Problem

The Mercurial dashboard kanban board (`workspace/mercurial_dashboard/`) reads
each project's `workspace/<project>/TODO.md` plus the global `docs/TODO.md`
and renders backlog/in-progress/done columns. Drag-to-done now writes back to
the source file (shipped 2026-07-23, see `markTaskDone` in
`server/kanban.mjs`). But there is still no way for an **agent** to propose a
new backlog item — every task in a TODO.md is either hand-written by Colton or
generated wholesale by Iris (`system.iris`) during her planning passes. Agents
that notice work (a scout finding a lead, a watchdog finding a bug, Vera
noticing a stale trigger) have no path into the backlog except a human
manually transcribing a memory/log entry into a TODO.md.

This spec adds a **proposal → approval → backlog** pipeline: any registered
agent can propose a task; Colton reviews and approves/rejects it from the
kanban UI; approved tasks are written into the target project's TODO.md and
appear in Backlog like any other card.

The separate mechanism for *how an agent actually emits a proposal* (CLI
helper, bus message shape, worked example) is specified in
[`2026-07-23-kanban-proposal-emission-design.md`](./2026-07-23-kanban-proposal-emission-design.md).
This doc covers the consumption side: schema, bridge routes, intake write,
and UI.

## Context / feasibility (verified)

- **The message bus already exists** (`system/bus/`) and is the OS's one
  agent-to-agent/agent-to-human channel (ground rule 3: one shared
  `schema.json` validates every message). `system/scripts/bus.py` is a
  **hand-rolled validator with zero extra dependencies** — it reads
  `schema.json` generically (required fields, `additionalProperties: false`,
  enum checks, the optional nested `action` object) rather than using a JSON
  Schema library. There is **no `if/then` conditional support** — a
  requirement like "field X is required only when type=Y" cannot live in the
  schema and must be enforced by the consumer.
- Messages `to: "board"` land in `system/bus/board/inbox/` (`board` is a
  real, pre-existing recipient id in `_get_known_agent_ids()` — used today by
  the cto.new approval flow). `system/bus/board/processed/` is the existing
  audit trail for messages Colton has acted on. `system/bus/board/verdicts/`
  exists as a directory but is **currently empty/unused** — no code writes
  verdict files there today. This design does not add verdict-file writing
  (see Decisions).
- `bus.py send` already validates schema + recipient and does an atomic
  temp-write + rename into the recipient's inbox. Any agent can shell out to
  it today; nothing new is needed on the sender side beyond a message that
  matches the (slightly extended) schema.
- Iris (`system/scripts/iris_plan.py`) rewrites each project's TODO.md on her
  planning cadence but **verbatim-preserves anything wrapped in
  `<!-- human-locked --> ... <!-- /human-locked -->`** — `extract_locked`
  swaps each block for a `<<<HUMAN_LOCKED_BLOCK_N>>>` sentinel before sending
  the file to the model, and `restore_locked` puts blocks back after
  (re-appending under a `## Human-locked (restored)` heading if a sentinel
  is ever dropped by the model, so a locked block can never silently vanish).
  An `agent-intake` locked block is therefore Iris-safe.
- `KanbanBoard.tsx`'s markdown parser only recognizes `- [ ]` / `- [x]` lines
  and section headings; HTML comments (the lock sentinels) are already
  ignored as "everything else" per `parseTodoMarkdown`'s rule 4. No parser
  change needed to have locked-block content show up as normal cards.
- `taskKey(boardId, text)` is a stable sha1 of `boardId + text`, so an
  approved proposal's card key is deterministic and de-duplicable against
  cards already on the board.

## Decisions

- **Transport:** proposals are ordinary bus messages, `to: "board"`,
  `type: "task_proposal"` (new enum value). No new inbox, no new CLI surface
  on the sender side — any agent that can already run `bus.py send` can
  propose a task.
- **Schema change:** add `"task_proposal"` to the `type` enum in
  `system/bus/schema.json`, and add an optional top-level `project` string
  property (board id: `"global"` or a `workspace/` dirname). Because
  `additionalProperties` is enforced generically off `properties`, this is
  the entire schema diff — every other message type is unaffected since they
  simply omit `project`.
- **"project required for task_proposal" enforced in the bridge, not the
  schema** — `bus.py`'s validator has no conditional-requirement support, and
  patching it to add one is out of scope (a hand-rolled `if/then` for one
  field is not worth the risk of a subtly-wrong generic implementation).
  The kanban bridge route rejects a `task_proposal` message missing `project`
  as an unprocessable proposal (surfaced in the UI, not silently dropped) —
  the message itself is still schema-valid bus mail either way.
- **Scope: project boards only.** `docs/TODO.md` (the global Portfolio board)
  is human-locked in its entirety and stays that way. A proposal with
  `project: "global"` is rejected the same way as a missing/unknown project.
- **No verdict-file writing.** `board/verdicts/` is unused today and adding a
  new writer there is speculative — nothing currently reads it. Decisions are
  recorded by moving the source message to `board/processed/` (the existing,
  actually-used audit trail) plus a structured line in
  `system/logs/mercurial_bridge.log`. If Colton later wants the proposing
  agent to receive an explicit reply, that's a follow-up (send a `type:
  "memo"` back to `from`) — flagged here, not built.
- **Approved-task write target:** a single locked block per project TODO,
  `<!-- human-locked: agent-intake --> ... <!-- /human-locked -->`, appended
  to end-of-file if absent, or appended-into (before the closing sentinel)
  if present. Using the *same* `<!-- human-locked -->` sentinel Iris already
  recognizes — no Iris code change needed.
- **Duplicate guard:** before writing, compute `taskKey(project, text)` and
  skip the write (but still move-to-processed, so the proposal doesn't loop
  forever) if a card with that key already exists on the live board.
- **UI:** proposals render as distinct cards (amber/dashed style, proposer +
  timestamp shown) pinned at the top of the target board's Backlog column —
  no new column. Two buttons, ✓ approve / ✗ reject. No drag interaction for
  proposal cards.
- **Rejected proposals:** moved to `processed/` with no TODO write. Not
  differently logged from approved ones beyond the `outcome` field in the log
  line — there is no undo.

## Components

### 1. `system/bus/schema.json`
- Add `"task_proposal"` to `properties.type.enum`.
- Add `properties.project: { "type": "string", "minLength": 1, "description":
  "Target board id for type=task_proposal (workspace/<project> dirname).
  Ignored on other message types." }`.

No other schema changes. `bus.py`'s existing generic validator picks both up
automatically (enum extension, and the new optional property is allowed
under `additionalProperties` since it's now declared).

### 2. `server/proposals.mjs` (new)
Pure logic module, mirrors the existing `kanban.mjs` split (fs/logic
separated from the HTTP layer, directly unit-testable).

Exports:
- `listProposals(boardInboxDir) -> Promise<Proposal[]>` — reads every `*.json`
  in `system/bus/board/inbox/`, keeps only `type === "task_proposal"`,
  skips (does not throw on) unparseable JSON or schema-invalid files —
  logs-and-continues so one bad file never breaks the whole scan. Returns
  `{ id, from, project, subject, body, ts, _file }` sorted oldest-first.
- `decideProposal(osRoot, boardInboxDir, boardProcessedDir, overlayPath,
  id, verdict)` — `verdict: 'approve' | 'reject'`.
  - Locates the message file by `id` under `boardInboxDir`; 404s (throws
    `Error` with `.status = 404`) if not found (already processed or bad id).
  - `reject`: move file to `boardProcessedDir` (atomic rename). Done.
  - `approve`:
    - Reject (400, `.status = 400`) if `project` missing, `"global"`, or the
      project has no `workspace/<project>/TODO.md`.
    - Compute `key = taskKey(project, subject)`; parse just the target
      project's TODO.md with the existing `parseTodoMarkdown` (already
      exported from `kanban.mjs`) and check the resulting card keys — no
      need for a full `buildBoards` scan (that also touches every other
      project and re-saves the overlay, which this path shouldn't trigger).
      If the key already exists, skip the write.
    - Otherwise, read the TODO.md, find or create the `agent-intake` locked
      block, append `- [ ] <subject> *(from <from>, <date>)*`, atomic-write.
    - Move message file to `boardProcessedDir`.
  - Returns `{ ok: true, written: boolean }` either way (written=false on
    dup-skip or reject).

### 3. `server/agentic-bridge.mjs` — two new routes
Same trust model as `/api/todos/state` (loopback-only bridge, no auth token,
this is a read-mostly local tool):

- `GET /api/todos/proposals` → `listProposals(...)`, `send(res, 200,
  { proposals })`.
- `POST /api/todos/proposals/decide` — body `{ id, verdict }`. Validates
  `verdict` is `'approve'|'reject'`; calls `decideProposal`; on success
  appends to `system/logs/mercurial_bridge.log`:
  `<ts> [mercurial_bridge] kanban_proposal id=<id> project=<project>
  verdict=<verdict> written=<bool> from=<from>`.
  Errors surface `err.status ?? 500`.

### 4. `KanbanBoard.tsx` — proposal cards
- New `fetchProposals()` / `postDecision(id, verdict)` fetch helpers,
  mirroring `fetchBoards`/`postState`.
- Poll proposals on the same 60s interval as boards (single combined
  `useEffect`, or a second lightweight interval — implementation detail for
  the plan).
- `ProposalCard` component: dashed amber border, shows `subject`, a small
  `from · relative time` line, and ✓/✗ buttons. Rendered above the mapped
  `cardsByColumn('backlog')` list, only for proposals whose `project` matches
  the currently-selected `boardId`.
- On ✓/✗: optimistic remove from the proposals list, POST decide, reload
  boards on success (approved task should now appear as a real backlog
  card), re-add + toast on failure (existing `showError` pattern).

### 5. Tests
`tests/kanban/proposals.test.mjs` (mirrors `tests/kanban/markdone.test.mjs`
style — real tmpdir fixtures, no mocking):
- `listProposals` returns only `task_proposal` messages, ignores other types
  and malformed JSON in the same directory.
- `decideProposal` reject: moves file, no TODO write.
- `decideProposal` approve: creates the `agent-intake` block when absent,
  appends into it when present, writes the expected line shape.
- `decideProposal` approve is a no-op write (but still processed) when the
  task already exists on the board.
- `decideProposal` approve on `project: "global"` or missing project throws
  400.
- `decideProposal` on unknown id throws 404.

## Data flow

```
agent (any) → bus.py send (schema validate) → system/bus/board/inbox/*.json
                                                        │
                                        GET /api/todos/proposals (bridge scans, filters type)
                                                        │
                                          kanban UI: proposal card in Backlog
                                                        │
                                     Colton clicks ✓ / ✗
                                                        │
                              POST /api/todos/proposals/decide {id, verdict}
                                        │                           │
                              approve: write TODO.md          reject: no write
                              (agent-intake locked block)
                                        │                           │
                              both: move inbox → board/processed/, log line
```

## Error handling

- Malformed/foreign JSON in `board/inbox/` — skipped during scan, never
  crashes `listProposals` (this directory is shared with other message
  types; a task_proposal filter, not an assumption that every file is one).
- Race: two decisions on the same id (double-click, or already processed by
  a prior request) — second one 404s cleanly (file already moved).
- Missing/invalid project — 400, surfaced as a UI error toast, message stays
  in inbox (not silently swallowed) so it can be corrected and retried, or
  manually rejected.
- TODO.md write failures (disk, permissions) — 500, message stays in inbox
  (not moved to processed) so nothing is lost; Colton can retry once fixed.

## Explicitly out of scope (v1)

- No proposal-emitting agent is wired up by this change — see the companion
  emission-mechanism doc for the producer side; this pipeline is the
  consumer half and is inert (shows nothing) until something emits.
- No reply/memo back to the proposing agent on decision.
- No global-board (`docs/TODO.md`) proposals.
- No editing a proposal's text before approval (approve as-written, or
  reject and let the agent re-propose).
- No un-approving / removing an already-written intake line (matches
  existing "done cards not draggable back" behavior — edit the TODO.md by
  hand if a mistake needs reverting).
