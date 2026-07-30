# Signal-Chain Canvas (Phase 2) — Design

## Context

Phase 1 (merged `2026-07-26`) instrumented the Agentic OS so every agent run gets a
correlated `run_id` and emits its tool-call primitives (`fetch/infer/emit/write/exec` +
`run_start/run_end`) to `system/logs/events.jsonl`, exposed live by the dashboard bridge
(`agentic-bridge.mjs`) as a `tool_call` SSE event type plus `GET /api/runs`. That work
produced the data; nothing renders it yet.

The user wants the Automation tab to show **the machinery that turns data input into
product** — a transfer-function / signal-chain view (`data → [block] → [block] → product`)
where blocks are the real tool-call primitives, watchable live as agents run. This is
distinct from the tab's existing content, an n8n-style editor for Vera's *reactive* rules
(`rules.yaml`) — that view shows the interrupt handlers; this one shows the forward data
path.

### Gap found while grounding this design in the real (not assumed) data

Task 3 of Phase 1 added fetch-outcome logging to `network_coordinator.log`, but never
wired it into `events.jsonl` — so today, `fetch` never appears on the `tool_call` stream.
Only `run_start`/`run_end` (every agent that sources `common.sh`), `infer` (only the two
Phase-1-instrumented scripts), `emit` (bus sends with `run_id` present), and `write`
(via the bridge's `fs.watch`) are real, live ops. This spec includes a small **Task 0** to
close that gap before building the canvas, so `fetch` is a genuine block, not a
permanently-dark one.

### Decisions (user-confirmed)

1. **All agents, always** — the canvas renders every manifest agent's chain simultaneously
   (like the existing rules canvas renders all 28 rules at once). Idle chains sit dim;
   active ones pulse. Not a per-agent drill-down, not an active-runs-only view.
2. **Ren gets minimal `events.jsonl` wiring first** (Task 0) so `fetch` genuinely lights up.
3. **Topology is observed, not guessed.** A block only appears on an agent's chain once
   that agent has actually emitted that op — never a fabricated "this is what this agent
   probably does" template. Honors the "never fabricate — read from source" invariant.
4. **Coexist with the rules view** — a `[ signal chain | rules ]` mode toggle on the
   existing Automation tab header; the rules editor is untouched.

---

## Architecture

Two-sided change, mirroring Phase 1's shape:

- **Backend (small):** Ren (`daemon.py`) appends one `events.jsonl`-shaped line per
  fetch outcome it already logs (Task 0), reusing Task 1's event shape
  (`{ts, run_id, agent, op, outcome, detail, seq}`) but written directly (Ren is a Python
  daemon, doesn't source `common.sh`'s bash emitter).
- **Frontend (the bulk of the work):** a new `SignalChainCanvas.tsx`, added as a second
  mode on the existing Automation tab, built on `@xyflow/react` (already a dependency,
  already used by the rules view — this is a 2D graph, not the hub's WebGL/Three.js
  stack, correcting an assumption from the Phase 1 plan). One new SSE listener in the
  existing shared `useAgenticStream.ts` hook feeds a new store slice; `GET /api/runs`
  bootstraps history on mount.

### Data flow

1. **Snapshot (on mount):** `GET /api/runs` → `{runs, recent_events}`. Group
   `recent_events` by `agent`; for each agent, build its observed op sequence in first-
   seen order (e.g. `run_start → infer → write → run_end`). Agents present in
   `manifest.agents` but absent from `recent_events` render as a single dim, unexpanded
   node (no chain to show yet — this is the honest state, not an error).
2. **Live (via SSE):** the existing single `EventSource` (`useAgenticStream.ts`) gets one
   new `es.addEventListener('tool_call', ...)` pushing into a new store action. For each
   incoming event: look up `event.agent` in the roster (built from `/api/manifest`,
   already fetched by the existing hook) — if unknown, drop it (roster is the source of
   truth for *who exists*, not the event stream); if known, (a) if this op type is new for
   that agent, append a block to its chain, (b) pulse the matching block + its inbound
   edge regardless.
3. No polling. SSE is the sole live source, matching every other tab's existing pattern.

### Components

- **`workspace/mercurial_dashboard/server/events.mjs`** (extend, pure): add a
  `buildChainsFromEvents(recentEvents, rosterAgentIds)` function — pure, testable,
  produces `Map<agentId, opSequence[]>` from a flat event list. This is the same logic
  the frontend needs; putting it in the already-shared pure module avoids duplicating it
  client-side, and the bridge can reuse it later if `/api/runs` ever needs to pre-shape
  chains server-side instead of raw events. (If duplicating a small pure function
  client-side turns out cleaner during implementation, that's an acceptable deviation —
  noted here as the default, not a hard requirement.)
- **`workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx`** (new):
  the graph itself. ~60 rows (one per manifest agent), each a small left-to-right chain of
  `GlassNode`s (reusing the existing node visual from the rules canvas — no new node
  component). Layout: simple vertical stack of horizontal chains (not a force-directed
  graph — with ~60 independent rows, a fixed layout is simpler and more legible than
  physics).
- **`AutomationCanvas.tsx`** (modify): add the `[ signal chain | rules ]` toggle in the
  header; mount `SignalChainCanvas` when selected. Existing rules-editing code and its
  `/api/rules`, `/api/workflows/stage`, `/api/workflows/apply` calls are untouched.
- **`src/state/store.ts`** (extend): new slice holding
  `Map<agentId, {ops: string[], lastEventAt: string}>` and a `pushToolCall(event)` action
  implementing the "extend if new op, always pulse" logic from the Data Flow section.
- **`src/state/useAgenticStream.ts`** (extend): one new `es.addEventListener('tool_call', ...)`
  block, following the existing `log_line`/`system_load` listener pattern exactly (same
  file, same style, no new hook).

### Error handling

- `GET /api/runs` failure on mount: canvas renders the roster with all-dim/no-chain
  agents (same as "no history yet") rather than blocking — matches the existing
  `/api/manifest`/`/api/projects` fetch-and-continue pattern in `useAgenticStream.ts`.
- SSE disconnect: `EventSource` auto-reconnects (existing behavior, untouched); on
  reconnect the bridge replays missed `tool_call` events from its ring buffer (already
  built in Phase 1) up to `Last-Event-ID`, so a brief disconnect doesn't lose recent pulses.
- An event for an agent not in the roster (e.g. a stale/renamed agent id) is silently
  dropped, not shown as a mystery node — never fabricate a roster entry from event data.

### Testing

- `buildChainsFromEvents` (or its client-side equivalent): pure-function unit tests in the
  existing `tests/events/` pattern — empty input, single agent, ops out of chronological
  order (must still build in first-seen order), an event for an unknown agent (must be
  excluded from chain-building but not crash), duplicate ops (must not duplicate blocks).
- Task 0 (Ren `events.jsonl` wiring): extend `workspace/network_coordinator/tests/test_events.py`
  — a fetch call with `run_id` set produces one `events.jsonl`-shaped line with
  `op=fetch`; a fetch call with no `run_id` produces none (never fabricate a run
  attribution).
- Manual verification: trigger an instrumented agent (career or storefront), watch its row
  build a chain live and pulse in order matching `events.jsonl`; switch between
  `[ signal chain | rules ]` modes and confirm the rules editor still works unchanged.

## Known ceilings (accepted, carried from Phase 1 or new here)

- Only agents that have run at least once since `events.jsonl`/the bridge's ring buffer
  started will show a chain; a freshly-registered agent with zero history is legitimately
  a bare dot until its first run — not a bug, the honest state.
- `exec` (subprocess calls like Telegram sends) has no dedicated emitter yet beyond what
  Phase 1 already covers incidentally; not added here, same "not every primitive is wired"
  ceiling as Phase 1's `exec` column.
- Fixed vertical-stack layout at ~60 rows will need scrolling; no attempt at a
  more elaborate spatial layout in this phase.

## Out of scope

- Phase 3 (drag-to-compose / codegen) — separate plan, unaffected by this one.
- Any change to the rules editor, `/api/rules`, `/api/workflows/*`.
- Inference model/token attribution (accepted Phase 1 ceiling, unchanged).
