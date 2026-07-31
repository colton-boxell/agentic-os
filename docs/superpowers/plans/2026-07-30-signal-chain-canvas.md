# Signal-Chain Canvas (Phase 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render the Automation tab's tool-call event stream (built in Phase 1) as a live
signal-chain view — every agent's observed `fetch/infer/emit/write` chain, pulsing as real
events arrive — coexisting with the existing rules editor via a mode toggle.

**Architecture:** A small backend addition (Ren starts emitting `fetch` outcomes to
`events.jsonl`, closing a Phase 1 gap) plus a pure chain-building function added to the
already-shared `events.mjs` module, consumed by `GET /api/runs` to pre-shape per-agent
chains server-side. The frontend gets one new store slice, one new SSE listener in the
existing shared hook, and a new `SignalChainCanvas.tsx` (built on `@xyflow/react`, the same
2D graph library the existing rules canvas already uses) mounted as a second mode on the
Automation tab.

**Tech Stack:** Python (stdlib only, daemon.py), Node.js (events.mjs, agentic-bridge.mjs),
React/TypeScript + zustand + @xyflow/react + framer-motion (all already dependencies).

## Global Constraints

- No new dependencies anywhere in this plan.
- Never fabricate an event or a topology entry: a block only appears on an agent's chain
  once that agent has actually emitted that op; an event for an agent not in the manifest
  roster is dropped, not rendered as a mystery node.
- Timestamps: America/Edmonton (`ZoneInfo("America/Edmonton")`, already imported as
  `EDMONTON` in `daemon.py`), matching Phase 1's convention.
- `events.jsonl` line shape stays `{ts, run_id, agent, op, outcome, detail, seq}` — Ren's
  new lines must match this exactly so `parseEventLine` (already written, unchanged)
  accepts them.
- Don't touch the existing rules editor, `/api/rules`, `/api/workflows/stage`,
  `/api/workflows/apply`, or any pre-existing SSE event type / REST endpoint's shape —
  additive only.
- Follow existing patterns exactly: `agentic-bridge.mjs`'s re-read-JSON-per-call style (no
  new caching layer), `store.ts`'s slice-interface-plus-plain-actions style, the existing
  `node --test tests/**/*.test.mjs` test convention (server-side), `pytest` for daemon.py.

---

### Task 0: Ren emits `fetch` outcomes to `events.jsonl`

**Files:**
- Modify: `workspace/network_coordinator/daemon.py` (imports/constants near the top;
  `deterministic_fetch` at ~line 421; its call site in `process_message`)
- Test: `workspace/network_coordinator/tests/test_events.py` (extend)

**Interfaces:**
- Produces: one `events.jsonl` line per fetch attempt (`op: "fetch"`, `outcome: "ok"|"empty"`),
  only when `run_id` is truthy — never written otherwise.
- Consumes: nothing new; reuses `deterministic_fetch`'s existing `run_id`/`msg_id` params
  (Phase 1) plus a new `agent` param sourced from `process_message`'s existing `from_agent`
  local variable.

- [ ] **Step 1: Write the failing test**

Add to `workspace/network_coordinator/tests/test_events.py` (the file already imports
`daemon`, `sys`, `Path`, `patch` — reuse those):

```python
def test_deterministic_fetch_appends_to_events_jsonl_when_run_id_present(tmp_path):
    events_path = tmp_path / "events.jsonl"
    with patch.object(daemon, "EVENTS_JSONL_PATH", events_path), \
         patch.object(daemon, "firecrawl_search", return_value=[
             {"url": "https://a.example", "title": "A", "markdown": "content-a"},
         ]), \
         patch.object(daemon, "firecrawl_scrape", return_value="content-b"):
        body = "SEARCH_QUERIES:\nsite:example.com widgets\nSCRAPE_URLS:\nhttps://b.example\n"
        daemon.deterministic_fetch(body, run_id="run-xyz", msg_id="msg-1", agent="contracting.scanner")

    import json
    lines = [json.loads(l) for l in events_path.read_text().splitlines()]
    assert len(lines) == 2  # one search line + one scrape line
    for line in lines:
        assert line["run_id"] == "run-xyz"
        assert line["agent"] == "contracting.scanner"
        assert line["op"] == "fetch"
        assert line["outcome"] == "ok"
    assert any("op=search" in l["detail"] for l in lines)
    assert any("op=scrape" in l["detail"] and "https://b.example" in l["detail"] for l in lines)


def test_deterministic_fetch_writes_nothing_to_events_jsonl_when_run_id_absent(tmp_path):
    events_path = tmp_path / "events.jsonl"
    with patch.object(daemon, "EVENTS_JSONL_PATH", events_path), \
         patch.object(daemon, "firecrawl_search", return_value=[]), \
         patch.object(daemon, "firecrawl_scrape", return_value=None):
        body = "SCRAPE_URLS:\nhttps://c.example\n"
        daemon.deterministic_fetch(body)  # no run_id -> nothing attributable

    assert not events_path.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python3 -m pytest workspace/network_coordinator/tests/test_events.py -k events_jsonl -v`
Expected: FAIL — `AttributeError: <module 'daemon'> does not have the attribute 'EVENTS_JSONL_PATH'`
(and `deterministic_fetch()` doesn't accept `agent=`).

- [ ] **Step 3: Implement in `daemon.py`**

Add the path constant next to the existing `BUS_DIR`/`LOGS_DIR` constants (near the top of
the file, after `LOGS_DIR = OS_ROOT / "system" / "logs"`):

```python
EVENTS_JSONL_PATH = OS_ROOT / "system" / "logs" / "events.jsonl"
```

Add a small emit helper, placed just above `deterministic_fetch`:

```python
def _append_events_jsonl(run_id: str, agent: str, op: str, outcome: str, detail: str = "") -> None:
    """Append one events.jsonl-shaped line, matching common.sh's emit_event shape
    (Phase 1). Never called when run_id is empty — an unattributed event is not
    written; never fabricate a run attribution."""
    if not run_id:
        return
    line = json.dumps({
        "ts": datetime.now(EDMONTON).isoformat(),
        "run_id": run_id,
        "agent": agent,
        "op": op,
        "outcome": outcome,
        "detail": detail,
        # ponytail: Ren serves many concurrent requests, not a single run, so no
        # per-run sequence counter applies here — the bridge orders by ts/arrival,
        # not seq (confirmed in Phase 1's final review), so seq=0 is safe.
        "seq": 0,
    })
    EVENTS_JSONL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS_JSONL_PATH.open("a") as f:
        f.write(line + "\n")
```

Replace `deterministic_fetch`'s signature and its two per-item loops (~lines 421-470):

```python
def deterministic_fetch(request_body: str, run_id: str = "", msg_id: str = "", agent: str = "") -> str:
    """Deterministic lane: the requester pins exact queries/URLs; no LLM anywhere.

    Body convention (either or both sections, one item per line):
        SEARCH_QUERIES:
        site:reddit.com/r/Edmonton EV charger
        SCRAPE_URLS:
        https://www.kijiji.ca/b-edmonton/ev-charger/k0l1700203

    Returns per-source markdown blocks with URLs, or None if nothing fetched
    (caller replies FETCH_FAILED — never a model-only fallback, which would
    hallucinate sources)."""
    queries, urls, section = [], [], None
    for line in request_body.splitlines():
        line = line.strip()
        if line == "SEARCH_QUERIES:":
            section = queries
        elif line == "SCRAPE_URLS:":
            section = urls
        elif not line:
            section = None
        elif section is not None:
            section.append(line)
    urls = [u for u in urls if u.startswith("https://") or u.startswith("http://")]

    rid = run_id or "-"
    blocks = []
    for query in queries[:MAX_SEARCH_QUERIES]:
        results = firecrawl_search(query)
        n_with_content = sum(1 for src in results if src["markdown"])
        outcome = "ok" if n_with_content else "empty"
        log.info(
            f"fetch run_id={rid!r} msg_id={msg_id or '-'!r} op=search "
            f"outcome={outcome} "
            f"query={query[:80]!r} results={n_with_content}"
        )
        _append_events_jsonl(run_id, agent, "fetch", outcome, f"op=search query={query[:80]!r} results={n_with_content}")
        for src in results:
            if src["markdown"]:
                blocks.append(f"=== {src['url']} ===\n{src['markdown'][:CHARS_PER_SOURCE]}")
    for url in urls[:MAX_SCRAPE_URLS]:
        markdown = firecrawl_scrape(url)
        outcome = "ok" if markdown else "empty"
        log.info(
            f"fetch run_id={rid!r} msg_id={msg_id or '-'!r} op=scrape "
            f"outcome={outcome} url={url}"
        )
        _append_events_jsonl(run_id, agent, "fetch", outcome, f"op=scrape url={url}")
        if markdown:
            blocks.append(f"=== {url} ===\n{markdown[:CHARS_PER_SCRAPE]}")
    if not blocks:
        return None
    log.info(f"Deterministic fetch: {len(queries)} queries + {len(urls)} urls -> {len(blocks)} blocks")
    return "\n\n".join(blocks)
```

Update the call site in `process_message` (the deterministic-fetch branch, which already
has `from_agent` in scope):

```python
        if FIRECRAWL_API_KEY and ("SEARCH_QUERIES:" in request_body or "SCRAPE_URLS:" in request_body):
            result = deterministic_fetch(request_body, run_id=run_id, msg_id=msg_id, agent=from_agent)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python3 -m pytest workspace/network_coordinator/tests/test_events.py -v`
Expected: all tests PASS (the 3 existing Phase 1 tests plus the 2 new ones).

- [ ] **Step 5: Commit**

```bash
git add workspace/network_coordinator/daemon.py workspace/network_coordinator/tests/test_events.py
git commit -m "feat(events): Ren emits fetch outcomes to events.jsonl, closing the Phase 1 fetch gap"
```

---

### Task 1: `buildChainsFromEvents` pure function

**Files:**
- Modify: `workspace/mercurial_dashboard/server/events.mjs` (add the function)
- Test: `workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs` (extend)

**Interfaces:**
- Produces: `buildChainsFromEvents(events: object[], rosterAgentIds: string[]): Map<string, {ops: string[], lastEventAt: string|null}>`
- Consumes: nothing new — operates on plain event objects already shaped like
  `parseEventLine`'s output (`{ts, run_id, agent, op, outcome, detail, seq}`).

- [ ] **Step 1: Write the failing test**

Add to `workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs` (the file already
imports from `'../../server/events.mjs'` — add `buildChainsFromEvents` to that import):

```javascript
import { parseEventLine, parseBusLogLine, RunTracker, buildChainsFromEvents } from '../../server/events.mjs';

test('buildChainsFromEvents gives every roster agent an entry, even with no events', () => {
  const chains = buildChainsFromEvents([], ['career.priya', 'storefront.scout']);
  assert.deepEqual(chains.get('career.priya'), { ops: [], lastEventAt: null });
  assert.deepEqual(chains.get('storefront.scout'), { ops: [], lastEventAt: null });
});

test('buildChainsFromEvents builds an agent\'s ops in first-seen order', () => {
  const events = [
    { ts: '2026-07-30T10:00:00-06:00', agent: 'career.priya', op: 'run_start' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'career.priya', op: 'infer' },
    { ts: '2026-07-30T10:00:02-06:00', agent: 'career.priya', op: 'write' },
  ];
  const chains = buildChainsFromEvents(events, ['career.priya']);
  assert.deepEqual(chains.get('career.priya').ops, ['run_start', 'infer', 'write']);
  assert.equal(chains.get('career.priya').lastEventAt, '2026-07-30T10:00:02-06:00');
});

test('buildChainsFromEvents orders by ts, not input array order', () => {
  const events = [
    { ts: '2026-07-30T10:00:02-06:00', agent: 'career.priya', op: 'write' },
    { ts: '2026-07-30T10:00:00-06:00', agent: 'career.priya', op: 'run_start' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'career.priya', op: 'infer' },
  ];
  const chains = buildChainsFromEvents(events, ['career.priya']);
  assert.deepEqual(chains.get('career.priya').ops, ['run_start', 'infer', 'write']);
});

test('buildChainsFromEvents drops events for agents outside the roster', () => {
  const events = [{ ts: '2026-07-30T10:00:00-06:00', agent: 'unknown.ghost', op: 'infer' }];
  const chains = buildChainsFromEvents(events, ['career.priya']);
  assert.equal(chains.has('unknown.ghost'), false);
  assert.deepEqual(chains.get('career.priya'), { ops: [], lastEventAt: null });
});

test('buildChainsFromEvents does not duplicate a repeated op', () => {
  const events = [
    { ts: '2026-07-30T10:00:00-06:00', agent: 'career.priya', op: 'infer' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'career.priya', op: 'infer' },
  ];
  const chains = buildChainsFromEvents(events, ['career.priya']);
  assert.deepEqual(chains.get('career.priya').ops, ['infer']);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs`
Expected: FAIL — `buildChainsFromEvents is not a function` (or `undefined`).

- [ ] **Step 3: Implement in `events.mjs`**

Add at the end of the file:

```javascript
// Builds each roster agent's observed tool-call chain from a flat event
// history, in first-seen (by ts) op order. Only ops an agent has actually
// emitted appear — topology is observed, never a guessed template (never
// fabricate). Every id in `rosterAgentIds` gets an entry, even with zero
// events, so the caller can render a complete roster with idle agents as
// bare/empty chains rather than omitting them.
export function buildChainsFromEvents(events, rosterAgentIds) {
  const chains = new Map();
  for (const id of rosterAgentIds) chains.set(id, { ops: [], lastEventAt: null });

  const sorted = [...events].sort((a, b) => String(a?.ts ?? '').localeCompare(String(b?.ts ?? '')));
  for (const event of sorted) {
    if (!event || typeof event.agent !== 'string' || typeof event.op !== 'string') continue;
    const chain = chains.get(event.agent);
    if (!chain) continue; // roster is the source of truth for who exists
    if (!chain.ops.includes(event.op)) chain.ops.push(event.op);
    if (!chain.lastEventAt || event.ts > chain.lastEventAt) chain.lastEventAt = event.ts;
  }
  return chains;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs`
Expected: all tests PASS (existing 6 + new 5 = 11).

- [ ] **Step 5: Wire it into `GET /api/runs`**

In `workspace/mercurial_dashboard/server/agentic-bridge.mjs`, add `buildChainsFromEvents`
to the existing `events.mjs` import (`import { parseEventLine, parseBusLogLine, RunTracker } from './events.mjs';`
becomes `import { parseEventLine, parseBusLogLine, RunTracker, buildChainsFromEvents } from './events.mjs';`),
then replace `getRuns` (currently `return { runs: runTracker.toJSON(), recent_events: toolCallRingBuffer.map((e) => e.data) };`):

```javascript
async function getRuns() {
  const recentEvents = toolCallRingBuffer.map((e) => e.data);
  let rosterAgentIds = [];
  try {
    const m = await readJSON(MANIFEST);
    rosterAgentIds = Object.keys(m.agents ?? {});
  } catch { /* manifest unreadable — chains will be empty, not fabricated */ }
  const chains = buildChainsFromEvents(recentEvents, rosterAgentIds);
  return {
    runs: runTracker.toJSON(),
    recent_events: recentEvents,
    chains: Object.fromEntries(chains),
  };
}
```

- [ ] **Step 6: Run the full test suite to verify no regression**

Run: `cd workspace/mercurial_dashboard && node --test tests/events/*.test.mjs tests/kanban/*.test.mjs`
Expected: all tests PASS.

Manual check: with the bridge running, `curl http://127.0.0.1:8787/api/runs | python3 -m json.tool`
and confirm the response now has a `chains` object keyed by every manifest agent id.

- [ ] **Step 7: Commit**

```bash
git add workspace/mercurial_dashboard/server/events.mjs workspace/mercurial_dashboard/server/agentic-bridge.mjs workspace/mercurial_dashboard/tests/events/parseEvents.test.mjs
git commit -m "feat(events): buildChainsFromEvents pure function, wired into GET /api/runs"
```

---

### Task 2: Store slice + SSE listener

**Files:**
- Modify: `workspace/mercurial_dashboard/src/state/store.ts`
- Modify: `workspace/mercurial_dashboard/src/state/useAgenticStream.ts`

**Interfaces:**
- Consumes: `GET /api/runs`'s `chains` field (Task 1); the `tool_call` SSE event type
  (Phase 1, already broadcast by the bridge — shape `{ts, run_id, agent, op, outcome,
  detail, seq}` or the synthetic `write` shape from `emitProductWrite`, both compatible).
- Produces: `useMercurial` store fields `chains: Record<string, AgentChain>` and
  `lastToolCall: ToolCallEvent | null`; actions `setInitialChains(chains)` and
  `pushToolCall(event)`. Task 3's canvas component consumes both by name.

- [ ] **Step 1: Add the slice types and interface to `store.ts`**

Add near the top, after the existing `TaskEvent` interface:

```typescript
/** One tool-call primitive event, from Phase 1's events.jsonl/bus.log/write stream. */
export interface ToolCallEvent {
  ts: string;
  run_id: string;
  agent: string;
  op: string;
  outcome: string;
  detail?: string;
  seq?: number;
}

/** One agent's observed tool-call chain — ops it has actually emitted, in first-seen order. */
export interface AgentChain {
  ops: string[];
  lastEventAt: string | null;
}
```

Add a new slice interface, near the other `*Slice` interfaces (after `TasksSlice`):

```typescript
interface ToolCallsSlice {
  chains: Record<string, AgentChain>;
  lastToolCall: ToolCallEvent | null;
  setInitialChains: (chains: Record<string, AgentChain>) => void;
  pushToolCall: (event: ToolCallEvent) => void;
}
```

- [ ] **Step 2: Add `ToolCallsSlice` to `MercurialStore` and implement its actions**

Change:
```typescript
export type MercurialStore = VeraSlice &
  AgentsSlice &
  TasksSlice &
  ProjectsSlice &
  SystemSlice &
  UISlice &
  PromptStreamSlice &
  ChatSlice;
```
to:
```typescript
export type MercurialStore = VeraSlice &
  AgentsSlice &
  TasksSlice &
  ProjectsSlice &
  SystemSlice &
  UISlice &
  PromptStreamSlice &
  ChatSlice &
  ToolCallsSlice;
```

Add the implementation inside the `create<MercurialStore>((set) => ({ ... }))` object,
after the existing `tasks`/`pushTask` block:

```typescript
  // tool calls (Phase 2 signal chain)
  chains: {},
  lastToolCall: null,
  setInitialChains: (chains) => set({ chains }),
  pushToolCall: (event) =>
    set((st) => {
      const existing = st.chains[event.agent];
      if (!existing) return { lastToolCall: event }; // unknown agent — still record for debugging, but don't fabricate a chain entry
      const ops = existing.ops.includes(event.op) ? existing.ops : [...existing.ops, event.op];
      return {
        chains: { ...st.chains, [event.agent]: { ops, lastEventAt: event.ts } },
        lastToolCall: event,
      };
    }),
```

- [ ] **Step 3: Wire the snapshot fetch + SSE listener into `useAgenticStream.ts`**

Add a new `setInitialChains` binding near the existing store bindings at the top of the hook:

```typescript
  const setInitialChains = useMercurial((s) => s.setInitialChains);
  const pushToolCall = useMercurial((s) => s.pushToolCall);
```

Add a new snapshot fetch, alongside the existing `/api/manifest`/`/api/projects` fetches:

```typescript
    fetch('/api/runs')
      .then((r) => r.json())
      .then((d) => !closed && setInitialChains(d.chains ?? {}))
      .catch(() => undefined);
```

Add a new SSE listener, alongside the existing `es.addEventListener('log_line', ...)` block:

```typescript
    es.addEventListener('tool_call', (e) => {
      const d = JSON.parse((e as MessageEvent).data) as ToolCallEvent;
      pushToolCall(d);
    });
```

Add `ToolCallEvent` to the existing `import type { TaskEvent } from './store';` line, making
it `import type { TaskEvent, ToolCallEvent } from './store';`.

- [ ] **Step 4: Verify the build**

Run: `cd workspace/mercurial_dashboard && npx tsc -b --noEmit`
Expected: no new type errors.

Manual check: start the frontend + bridge (`npm run bridge` and `npm run dev` in separate
terminals), open the dashboard, open browser devtools, and confirm no console errors from
the new fetch/listener (the signal-chain canvas itself doesn't exist yet — Task 3 — so
nothing renders differently yet; this step only proves the plumbing doesn't crash).

- [ ] **Step 5: Commit**

```bash
git add workspace/mercurial_dashboard/src/state/store.ts workspace/mercurial_dashboard/src/state/useAgenticStream.ts
git commit -m "feat(signal-chain): add chains store slice + tool_call SSE listener"
```

---

### Task 3: `SignalChainCanvas` + mode toggle

**Files:**
- Create: `workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx`
- Modify: `workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx:294-311`
  (header) — add the mode toggle and conditional mount
- Modify: `workspace/mercurial_dashboard/src/components/canvas/GlassNode.tsx` — add an
  optional `pulsing` visual state (small, additive — no new component)

**Interfaces:**
- Consumes: `chains: Record<string, AgentChain>`, `lastToolCall: ToolCallEvent | null`,
  `agents: AgentInfo[]` (Task 2 + the pre-existing `AgentsSlice`, already populated by the
  existing `/api/manifest` fetch in `useAgenticStream.ts` — no new fetch needed here).
- Produces: nothing consumed by later tasks — this is the leaf of the plan.

- [ ] **Step 1: Extend `GlassNode` with a `pulsing` visual state**

Replace `GlassNode.tsx`'s body (the file is 31 lines, shown in full for context — this is
the complete new version):

```tsx
import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

const kindColor: Record<string, string> = {
  sensor:    'border-arc-500/40 text-arc-300',
  action:    'border-ember-500/40 text-ember-300',
  throttle:  'border-volt-500/40 text-volt-400',
  modifier:  'border-volt-500/30 text-volt-300',
  schedule:  'border-mercury-500/40 text-mercury-300',
  run_start: 'border-mercury-500/40 text-mercury-300',
  run_end:   'border-mercury-500/40 text-mercury-300',
  fetch:     'border-arc-500/40 text-arc-300',
  infer:     'border-volt-500/40 text-volt-400',
  emit:      'border-ember-500/40 text-ember-300',
  write:     'border-mercury-100/40 text-mercury-100',
};

/** Liquid-glass React Flow node — Mercurial rendering of a Vera rule element
 * or (Phase 2) a signal-chain tool-call block. `pulsing` briefly highlights
 * the node when a live tool_call event lands on it. */
export const GlassNode = memo(function GlassNode({ data }: NodeProps) {
  const d = data as {
    label: string;
    kind: string;
    rule?: string;
    throttle?: number;
    pulsing?: boolean;
  };
  const tone = kindColor[d.kind] ?? kindColor.schedule;

  return (
    <div
      className={`glass-deep min-w-40 rounded-xl border px-4 py-2.5 transition-shadow duration-300 ${tone} ${
        d.pulsing ? 'shadow-glow-volt ring-1 ring-volt-400' : ''
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-mercury-500 !border-0 !h-2 !w-2" />
      <div className="label-mercurial">{d.kind}</div>
      <div className="mt-0.5 text-xs font-extralight text-mercury-100">{d.label}</div>
      {d.rule && (
        <div className="mt-1 truncate text-[9px] font-light text-mercury-600">{d.rule}</div>
      )}
      {typeof d.throttle === 'number' && (
        <div className="mt-0.5 text-[9px] font-light text-volt-500">throttle {d.throttle}m</div>
      )}
      <Handle type="source" position={Position.Right} className="!bg-mercury-500 !border-0 !h-2 !w-2" />
    </div>
  );
});
```

(`shadow-glow-volt` is an existing utility class — already used elsewhere in
`AutomationCanvas.tsx` for the staged-changes indicator dot.)

- [ ] **Step 2: Create `SignalChainCanvas.tsx`**

```tsx
import { memo, useEffect, useMemo, useState } from 'react';
import { ReactFlow, Background, useNodesState, useEdgesState, type Node, type Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { GlassNode } from './GlassNode';
import { palette } from '../../theme/tokens';
import { useMercurial } from '../../state/store';

const nodeTypes = { glass: GlassNode };

const ROW_HEIGHT = 70;
const COL_WIDTH = 170;

/**
 * Signal-Chain Canvas — the forward data path: data -> [fetch] -> [infer] ->
 * [emit] -> [write] -> product, one row per manifest agent. Topology is
 * observed from real events (Phase 1's tool-call stream), never guessed:
 * an agent with no history yet renders as a single bare label, and a block
 * only appears once that agent has actually emitted that op. Live tool_call
 * events pulse the matching block + its inbound edge.
 */
export const SignalChainCanvas = memo(function SignalChainCanvas() {
  const agents = useMercurial((s) => s.agents);
  const chains = useMercurial((s) => s.chains);
  const lastToolCall = useMercurial((s) => s.lastToolCall);
  const [pulsingNodeId, setPulsingNodeId] = useState<string | null>(null);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // Rebuild the graph whenever the roster or any chain's op list changes.
  // (Cheap: ~60 agents, a handful of ops each — no memo-thrash risk.)
  const rosterKey = useMemo(
    () => agents.map((a) => `${a.id}:${(chains[a.id]?.ops ?? []).join(',')}`).join('|'),
    [agents, chains],
  );

  useEffect(() => {
    const n: Node[] = [];
    const e: Edge[] = [];
    const sortedAgents = [...agents].sort((a, b) => a.id.localeCompare(b.id));

    sortedAgents.forEach((agent, row) => {
      const y = 40 + row * ROW_HEIGHT;
      const ops = chains[agent.id]?.ops ?? [];
      const labelId = `${agent.id}:label`;
      n.push({
        id: labelId,
        type: 'glass',
        position: { x: 20, y },
        data: { label: agent.id, kind: 'schedule' },
      });
      let prevId = labelId;
      ops.forEach((op, col) => {
        const blockId = `${agent.id}:${op}`;
        n.push({
          id: blockId,
          type: 'glass',
          position: { x: 20 + (col + 1) * COL_WIDTH, y },
          data: { label: op, kind: op, pulsing: pulsingNodeId === blockId },
        });
        e.push({
          id: `${blockId}:edge`,
          source: prevId,
          target: blockId,
          animated: true,
          style: { stroke: palette.arc[500], strokeWidth: 1.5 },
        });
        prevId = blockId;
      });
    });

    setNodes(n);
    setEdges(e);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rosterKey, pulsingNodeId, setNodes, setEdges]);

  // Live pulse: a new tool_call landed — flash its block for 600ms.
  useEffect(() => {
    if (!lastToolCall) return;
    const blockId = `${lastToolCall.agent}:${lastToolCall.op}`;
    setPulsingNodeId(blockId);
    const timer = setTimeout(() => setPulsingNodeId(null), 600);
    return () => clearTimeout(timer);
  }, [lastToolCall]);

  return (
    <div className="glass relative flex-1 overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        fitView
        proOptions={{ hideAttribution: true }}
      >
        <Background />
      </ReactFlow>
    </div>
  );
});
```

- [ ] **Step 3: Add the mode toggle to `AutomationCanvas.tsx`**

Add a `mode` state near the top of the component (after `const [hasStagedChanges, setHasStagedChanges] = useState(false);`
at line 140):

```typescript
  const [mode, setMode] = useState<'signal-chain' | 'rules'>('signal-chain');
```

Add the `SignalChainCanvas` import at the top of the file:

```typescript
import { SignalChainCanvas } from './SignalChainCanvas';
```

Replace the header's label block (lines 299-310):

```tsx
        <div className="flex items-center gap-2">
          <span className="label-mercurial">automation canvas</span>
          <div className="ml-2 flex items-center gap-1 rounded-lg border border-white/[0.06] p-0.5">
            <button
              onClick={() => setMode('signal-chain')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'signal-chain' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              signal chain
            </button>
            <button
              onClick={() => setMode('rules')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'rules' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              rules
            </button>
          </div>
          {mode === 'rules' && hasStagedChanges && (
            <span
              className="h-2 w-2 rounded-full bg-volt-500 shadow-glow-volt"
              title="staged changes pending"
            />
          )}
          <span className="ml-1 text-[10px] font-light text-mercury-600">
            {mode === 'signal-chain' ? 'live tool-call stream · read-only' : 'vera rules.yaml · staged edits only'}
          </span>
        </div>
```

Wrap the existing `ReactFlow` rules-editor block (everything from the second `<div>` at
line 328 down through its closing tag, plus the palette drawer and inspector) so it only
renders in `'rules'` mode, and mount `SignalChainCanvas` in `'signal-chain'` mode. Find the
line `<div` at 328 (the ReactFlow container `onDrop`/`onDragOver` div — the one holding the
actual `<ReactFlow>` rules graph, drawer, and inspector) and its matching closing `</div>`
near the end of the `return (...)` block; wrap that whole subtree in
`{mode === 'rules' && ( ... )}`, and add `{mode === 'signal-chain' && <SignalChainCanvas />}`
as a sibling immediately before it, inside the outer `<div className="glass relative flex-1 overflow-hidden">`.

- [ ] **Step 4: Verify the build**

Run: `cd workspace/mercurial_dashboard && npx tsc -b --noEmit`
Expected: no new type errors.

- [ ] **Step 5: Manual verification**

Start the bridge and frontend (`npm run bridge`, `npm run dev`), open the dashboard,
navigate to the Automation tab — confirm it opens in "signal chain" mode by default,
showing one row per agent (idle agents as bare labels). Click "rules" and confirm the
existing rules editor still works exactly as before (drag palette items, stage changes).
Click back to "signal chain". Trigger an instrumented agent (career search or a
contracting scan) from a terminal and watch its row build a chain live, with the active
block flashing in order matching `system/logs/events.jsonl`.

- [ ] **Step 6: Commit**

```bash
git add workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx workspace/mercurial_dashboard/src/components/canvas/GlassNode.tsx
git commit -m "feat(signal-chain): SignalChainCanvas + mode toggle on the Automation tab"
```

---

## Known ceilings (carried from the design doc)

- Idle-forever agents with zero history render as a bare label — the honest state, not a bug.
- `exec` (subprocess calls) has no dedicated emitter; not added in this plan.
- Fixed vertical-stack layout at ~60 rows requires scrolling; no force-directed/compact
  layout attempted here.
- Inference model/token attribution remains the Phase 1 ceiling (unchanged).

## Build order

Task 0 (Ren fetch wiring) → Task 1 (chain-building + `/api/runs`) → Task 2 (store + SSE) →
Task 3 (the canvas itself). Each is independently testable; Task 3 depends on all three
prior tasks being live. After code changes, run `graphify update .`.
