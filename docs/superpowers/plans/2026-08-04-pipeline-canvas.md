# Pipeline Canvas Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Automation tab's `signal-chain` mode with a `pipeline` mode showing the OS's money-generating structure as 5 live-wired bands (Allocator/Streams/Pipeline stages/Substrate/Clock), surfacing the per-stream ledger and previously-unsurfaced GA4/Payhip analytics.

**Architecture:** Two small backend additions (`server/finance.mjs`, two new routes + one extended field in `agentic-bridge.mjs`) plus one new frontend component (`PipelineCanvas.tsx`) that reuses existing store data and endpoints wherever the spec calls for reuse. `SignalChainCanvas.tsx` is deleted — its only consumer is the mode it's replacing, and its data (not its component) lives on inside the new Substrate band.

**Tech Stack:** Node.js (`node:test`/`node:assert` for backend tests, ESM `.mjs`), React + TypeScript + Tailwind (no ReactFlow for the new component — plain divs, matching `N8nPanel`'s existing pattern), Zustand (`useMercurial` store, already wired).

## Global Constraints

- Backend modules follow the existing pattern: pure, parameter-driven `async function` exports in a small dedicated `.mjs` file (see `usage.mjs`, `proposals.mjs`), never touching module-level constants directly — this is what makes them unit-testable with `node --test` against a tmp dir.
- `agentic-bridge.mjs` route registration is a single `if (req.method === 'X' && url.pathname === 'Y') return send(res, code, await getZ());` line — no new routing abstraction.
- Frontend fetches follow `N8nPanel`'s convention: `.catch()` → an explicit "unavailable"/offline-shaped state, never an uncaught rejection.
- No ReactFlow in the new component — this view is read-only and non-spatial.
- `rules` and `n8n` modes and their code are untouched.

---

## Task 1: `finance.mjs` — `getFinanceStreams`

**Files:**
- Create: `workspace/mercurial_dashboard/server/finance.mjs`
- Test: `workspace/mercurial_dashboard/tests/finance/finance.test.mjs`

**Interfaces:**
- Produces: `export async function getFinanceStreams(streamsJsonPath, ledgerScriptPath)` → returns the parsed `streams_pnl.json` shape (`{ generated, streams: { [name]: { '30d'|'ytd'|'lifetime': { revenue, expected, cost, net } } }, total: {...} }`), regenerating via `ledger.py report` if the file is missing, and returning `{ generated: null, streams: {}, total: null }` if regeneration itself fails.

- [ ] **Step 1: Write the failing tests**

```javascript
// workspace/mercurial_dashboard/tests/finance/finance.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { getFinanceStreams } from '../../server/finance.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const LEDGER_SCRIPT = path.resolve(
  __dirname,
  '../../../accounting_and_forecast_new/scripts/ledger.py',
);

test('getFinanceStreams reads an existing streams_pnl.json verbatim', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const fixture = {
    generated: '2026-08-04T00:00:00-06:00',
    streams: { products: { lifetime: { revenue: 10, expected: 0, cost: 2.5, net: 7.5 } } },
    total: { lifetime: { revenue: 10, expected: 0, cost: 2.5, net: 7.5 } },
  };
  await fsp.writeFile(path.join(dir, 'streams_pnl.json'), JSON.stringify(fixture));
  const result = await getFinanceStreams(path.join(dir, 'streams_pnl.json'), LEDGER_SCRIPT);
  assert.deepEqual(result, fixture);
});

test('getFinanceStreams regenerates via ledger.py when the file is missing', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(path.join(dir, 'streams_pnl.json'), LEDGER_SCRIPT);
  assert.equal(typeof result.generated, 'string');
  assert.ok(Object.keys(result.streams).includes('products'));
  assert.equal(result.streams.products.lifetime.net, 0);
});

test('getFinanceStreams never throws when ledger.py itself is unreachable', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(
    path.join(dir, 'streams_pnl.json'),
    path.join(dir, 'no-such-script.py'),
  );
  assert.deepEqual(result, { generated: null, streams: {}, total: null });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd workspace/mercurial_dashboard && node --test tests/finance/finance.test.mjs`
Expected: FAIL — `finance.mjs` does not exist yet (`Cannot find module`).

- [ ] **Step 3: Write the minimal implementation**

```javascript
// workspace/mercurial_dashboard/server/finance.mjs
import fsp from 'node:fs/promises';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFilePromise = promisify(execFile);

const EMPTY_REPORT = { generated: null, streams: {}, total: null };

/**
 * Read the ledger's streams_pnl.json, regenerating it once via `ledger.py
 * report` if it doesn't exist yet (fresh deployment, cron hasn't run). Never
 * throws — a broken ledger must not take down the dashboard's health.
 */
export async function getFinanceStreams(streamsJsonPath, ledgerScriptPath) {
  try {
    return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
  } catch {
    // Missing or unreadable — try regenerating once via the ledger CLI,
    // pointed at this file's own directory (ledger.py's AOS_FINANCE_DIR
    // override) so tests never touch the real data/finance/.
    try {
      await execFilePromise('python3', [ledgerScriptPath, 'report'], {
        env: { ...process.env, AOS_FINANCE_DIR: path.dirname(streamsJsonPath) },
      });
      return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
    } catch {
      return EMPTY_REPORT;
    }
  }
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd workspace/mercurial_dashboard && node --test tests/finance/finance.test.mjs`
Expected: PASS (3/3)

- [ ] **Step 5: Commit**

```bash
git add workspace/mercurial_dashboard/server/finance.mjs workspace/mercurial_dashboard/tests/finance/finance.test.mjs
git commit -m "feat(mercurial-dashboard): add getFinanceStreams reading the per-stream ledger"
```

---

## Task 2: `finance.mjs` — `getProductAnalytics`

**Files:**
- Modify: `workspace/mercurial_dashboard/server/finance.mjs`
- Modify: `workspace/mercurial_dashboard/tests/finance/finance.test.mjs`

**Interfaces:**
- Consumes: nothing from Task 1 (independent function, same file).
- Produces: `export async function getProductAnalytics(analyticsDir)` → `{ ga4: {fetched_at, period_days, sessions, pageviews, users, referrers, countries} | null, sales: SaleRecord[] }` where `SaleRecord = { received_at, product_name, product_id, purchase_id, price, currency, quantity, country, referrer, coupon_code }` (the exact shape `payhip_webhook.py` writes).

- [ ] **Step 1: Write the failing tests**

```javascript
// append to workspace/mercurial_dashboard/tests/finance/finance.test.mjs
import { getProductAnalytics } from '../../server/finance.mjs';

test('getProductAnalytics picks the lexically-latest ga4 snapshot and reads sales', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  await fsp.writeFile(path.join(dir, 'ga4_2026-07-26.json'), JSON.stringify({ sessions: '3' }));
  await fsp.writeFile(path.join(dir, 'ga4_2026-08-02.json'), JSON.stringify({ sessions: '9' }));
  await fsp.writeFile(
    path.join(dir, 'sales.json'),
    JSON.stringify([{ received_at: '2026-08-01T00:00:00 MDT', product_name: 'x', product_id: '1',
      purchase_id: 'p1', price: '10', currency: 'USD', quantity: '1', country: 'CA',
      referrer: '', coupon_code: '' }]),
  );
  const result = await getProductAnalytics(dir);
  assert.equal(result.ga4.sessions, '9');
  assert.equal(result.sales.length, 1);
  assert.equal(result.sales[0].product_name, 'x');
});

test('getProductAnalytics returns nulls/empties when nothing has run yet', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getProductAnalytics(dir);
  assert.deepEqual(result, { ga4: null, sales: [] });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd workspace/mercurial_dashboard && node --test tests/finance/finance.test.mjs`
Expected: FAIL — `getProductAnalytics` is not exported yet.

- [ ] **Step 3: Write the minimal implementation**

```javascript
// append to workspace/mercurial_dashboard/server/finance.mjs
const GA4_FILE_RE = /^ga4_\d{4}-\d{2}-\d{2}\.json$/;

/**
 * Latest weekly GA4 snapshot + accumulated Payhip webhook sales, both from
 * research_synthesis/marketing/analytics/. Missing files are the expected
 * steady state until the first real snapshot/sale lands, not an error.
 */
export async function getProductAnalytics(analyticsDir) {
  let ga4 = null;
  try {
    const files = (await fsp.readdir(analyticsDir)).filter((f) => GA4_FILE_RE.test(f)).sort();
    if (files.length > 0) {
      ga4 = JSON.parse(await fsp.readFile(path.join(analyticsDir, files[files.length - 1]), 'utf8'));
    }
  } catch { /* directory doesn't exist yet */ }

  let sales = [];
  try {
    sales = JSON.parse(await fsp.readFile(path.join(analyticsDir, 'sales.json'), 'utf8'));
  } catch { /* no sales recorded yet */ }

  return { ga4, sales };
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd workspace/mercurial_dashboard && node --test tests/finance/finance.test.mjs`
Expected: PASS (5/5)

- [ ] **Step 5: Commit**

```bash
git add workspace/mercurial_dashboard/server/finance.mjs workspace/mercurial_dashboard/tests/finance/finance.test.mjs
git commit -m "feat(mercurial-dashboard): add getProductAnalytics for GA4 + Payhip sales"
```

---

## Task 3: Wire `finance.mjs` into `agentic-bridge.mjs` + extend `getHealth()`

**Files:**
- Modify: `workspace/mercurial_dashboard/server/agentic-bridge.mjs`

**Interfaces:**
- Consumes: `getFinanceStreams(streamsJsonPath, ledgerScriptPath)` and `getProductAnalytics(analyticsDir)` from Task 1/2.
- Produces: `GET /api/finance/streams`, `GET /api/finance/product-analytics`, and `GET /api/health` gains a `todo_updated_at` field. These are the exact URLs Task 5's frontend fetches.

- [ ] **Step 1: Add the import and path constants**

In `workspace/mercurial_dashboard/server/agentic-bridge.mjs`, add to the existing import block (near the other local module imports, after `import { parseEventLine, ... } from './events.mjs';`):

```javascript
import { getFinanceStreams, getProductAnalytics } from './finance.mjs';
```

Add to the existing constants block (near `const EDU_ROOT = ...` / `const EDU_SR_DIR = ...`):

```javascript
const LEDGER_SCRIPT   = path.join(PROJECTS_ROOT, 'accounting_and_forecast_new/scripts/ledger.py');
const STREAMS_JSON    = path.join(OS_ROOT, 'data/finance/streams_pnl.json');
const ANALYTICS_DIR   = path.join(PROJECTS_ROOT, 'research_synthesis/marketing/analytics');
const TODO_MD         = path.join(OS_ROOT, 'docs/TODO.md');
```

- [ ] **Step 2: Extend `getHealth()`**

Replace the existing `getHealth()` function (currently lines 366-374):

```javascript
async function getHealth() {
  let todoUpdatedAt = null;
  try { todoUpdatedAt = (await fsp.stat(TODO_MD)).mtime.toISOString(); } catch { /* docs/TODO.md not present in this checkout */ }
  return {
    ok:              true,
    clients:         clients.size,
    watchers:        watcherCount,
    quota_remaining: await getRenQuota(),
    staged_count:    await countStagedFiles(),
    todo_updated_at: todoUpdatedAt,
  };
}
```

- [ ] **Step 3: Register the two new routes**

In the route-registration block (alongside the other `if (req.method === 'GET' && url.pathname === '/api/...')` lines, e.g. right after the `/api/n8n/executions` line):

```javascript
    if (req.method === 'GET' && url.pathname === '/api/finance/streams') {
      return send(res, 200, await getFinanceStreams(STREAMS_JSON, LEDGER_SCRIPT));
    }
    if (req.method === 'GET' && url.pathname === '/api/finance/product-analytics') {
      return send(res, 200, await getProductAnalytics(ANALYTICS_DIR));
    }
```

- [ ] **Step 4: Verify manually**

Run: `cd workspace/mercurial_dashboard && npm run bridge` (in one terminal), then in another:

```bash
curl -s http://127.0.0.1:8787/api/finance/streams | head -c 200
curl -s http://127.0.0.1:8787/api/finance/product-analytics | head -c 200
curl -s http://127.0.0.1:8787/api/health | grep todo_updated_at
```

Expected: all three return valid JSON (first two show the 8-stream zero-state or real data if the ledger has run; health includes a `todo_updated_at` ISO string or `null`), no 500s, no bridge crash in the terminal running it.

- [ ] **Step 5: Commit**

```bash
git add workspace/mercurial_dashboard/server/agentic-bridge.mjs
git commit -m "feat(mercurial-dashboard): wire finance.mjs into the bridge, extend /api/health"
```

---

## Task 4: Rename `signal-chain` mode to `pipeline`, remove `SignalChainCanvas`

**Files:**
- Modify: `workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx`
- Delete: `workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx`

**Interfaces:**
- Consumes: nothing new yet — this task only renames the mode and clears the slot `PipelineCanvas` will occupy in Task 5.
- Produces: a `mode` state of type `'pipeline' | 'rules' | 'n8n'`, defaulting to `'pipeline'`, with an empty render branch (`{mode === 'pipeline' && null}`) that Task 5 fills in.

- [ ] **Step 1: Rename the mode type and default (line 143)**

```typescript
  const [mode, setMode] = useState<'pipeline' | 'rules' | 'n8n'>('pipeline');
```

- [ ] **Step 2: Rename the mode button (lines 305-312)**

```tsx
            <button
              onClick={() => setMode('pipeline')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'pipeline' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              pipeline
            </button>
```

- [ ] **Step 3: Update the mode-description subtitle (lines 336-342)**

```tsx
          <span className="ml-1 text-[10px] font-light text-mercury-600">
            {mode === 'pipeline'
              ? 'streams · pipeline stages · agent substrate — read-only'
              : mode === 'rules'
                ? 'vera rules.yaml · staged edits only'
                : 'webhooks & third-party integrations · human-authored, read-only here'}
          </span>
```

- [ ] **Step 4: Swap the render branch (line 362) and remove the now-dead import**

Replace:
```tsx
      {mode === 'signal-chain' && <SignalChainCanvas />}
```
with:
```tsx
      {mode === 'pipeline' && null /* Task 5 fills this in */}
```

Remove the now-unused import line near the top of the file:
```typescript
import { SignalChainCanvas } from './SignalChainCanvas';
```

- [ ] **Step 5: Delete the orphaned component file**

```bash
rm workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx
```

- [ ] **Step 6: Verify manually**

Run: `cd workspace/mercurial_dashboard && npm run build`
Expected: `tsc -b` succeeds — no dangling import errors, no unused-variable errors from the removed `SignalChainCanvas` reference.

- [ ] **Step 7: Commit**

```bash
git add workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx
git rm workspace/mercurial_dashboard/src/components/canvas/SignalChainCanvas.tsx
git commit -m "refactor(mercurial-dashboard): rename signal-chain mode to pipeline, drop SignalChainCanvas"
```

---

## Task 5: Build `PipelineCanvas.tsx`

**Files:**
- Create: `workspace/mercurial_dashboard/src/components/canvas/PipelineCanvas.tsx`
- Modify: `workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx`

**Interfaces:**
- Consumes:
  - Store (existing, no changes): `useMercurial((s) => s.agents): AgentInfo[]`, `useMercurial((s) => s.chains): Record<string, AgentChain>`, `useMercurial((s) => s.veraState): SystemState`, `useMercurial((s) => s.lastPass): string | null`, `useMercurial((s) => s.triggersToday): number`.
  - `GET /api/finance/streams` → `{ generated, streams: Record<string, { '30d'|'ytd'|'lifetime': { revenue: number, expected: number, cost: number, net: number } }>, total }` (Task 3).
  - `GET /api/finance/product-analytics` → `{ ga4: {...} | null, sales: SaleRecord[] }` (Task 3).
  - `GET /api/todos/proposals` (existing, header `'x-mercurial-token': (window as any).__MERCURIAL_TOKEN__ ?? ''`) → `{ proposals: unknown[] }`.
  - `GET /api/health` → now includes `todo_updated_at: string | null` (Task 3).
- Produces: `export const PipelineCanvas: React.FC` (memoized, matching `N8nPanel`'s `memo(function PipelineCanvas() {...})` pattern), no props.

- [ ] **Step 1: Write the component**

```tsx
// workspace/mercurial_dashboard/src/components/canvas/PipelineCanvas.tsx
import { memo, useEffect, useState } from 'react';
import { useMercurial } from '../../state/store';
import { StatusDot } from '../primitives/StatusDot';

const POLL_MS = 30000;

type StreamWindow = { revenue: number; expected: number; cost: number; net: number };
type StreamEntry = Record<'30d' | 'ytd' | 'lifetime', StreamWindow>;
type StreamsResponse = {
  generated: string | null;
  streams: Record<string, StreamEntry>;
  total: StreamEntry | null;
};

type Ga4Snapshot = {
  fetched_at: string;
  period_days: number;
  sessions: string;
  pageviews: string;
  users: string;
  referrers: { source: string; sessions: string }[];
  countries: { country: string; sessions: string }[];
};
type SaleRecord = {
  received_at: string; product_name: string; price: string; currency: string;
};
type ProductAnalytics = { ga4: Ga4Snapshot | null; sales: SaleRecord[] };

const mercurialToken = () => (window as any).__MERCURIAL_TOKEN__ ?? '';

const fmt = (n: number) => `$${n.toFixed(2)}`;

export const PipelineCanvas = memo(function PipelineCanvas() {
  const agents = useMercurial((s) => s.agents);
  const chains = useMercurial((s) => s.chains);
  const veraState = useMercurial((s) => s.veraState);
  const lastPass = useMercurial((s) => s.lastPass);
  const triggersToday = useMercurial((s) => s.triggersToday);

  const [streams, setStreams] = useState<StreamsResponse | null>(null);
  const [streamsError, setStreamsError] = useState(false);
  const [pendingCount, setPendingCount] = useState<number | null>(null);
  const [todoUpdatedAt, setTodoUpdatedAt] = useState<string | null>(null);
  const [substrateOpen, setSubstrateOpen] = useState(false);
  const [productDetail, setProductDetail] = useState<ProductAnalytics | null>(null);
  const [productOpen, setProductOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const [s, p, h] = await Promise.all([
          fetch('/api/finance/streams').then((r) => r.json()),
          fetch('/api/todos/proposals', { headers: { 'x-mercurial-token': mercurialToken() } })
            .then((r) => r.json()).catch(() => ({ proposals: [] })),
          fetch('/api/health').then((r) => r.json()),
        ]);
        if (cancelled) return;
        setStreams(s);
        setStreamsError(false);
        setPendingCount(Array.isArray(p.proposals) ? p.proposals.length : 0);
        setTodoUpdatedAt(h.todo_updated_at ?? null);
      } catch {
        if (!cancelled) setStreamsError(true);
      }
    };
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  const openProductDetail = async () => {
    setProductOpen((o) => !o);
    if (productDetail) return;
    try {
      const data = await fetch('/api/finance/product-analytics').then((r) => r.json());
      setProductDetail(data);
    } catch {
      setProductDetail({ ga4: null, sales: [] });
    }
  };

  const ACTIVE_WINDOW_MS = 5 * 60_000;
  const now = Date.now();
  const activeCount = Object.values(chains).filter(
    (c) => c.lastEventAt && now - new Date(c.lastEventAt).getTime() < ACTIVE_WINDOW_MS,
  ).length;

  const veraColor = veraState === 'acting' ? 'volt' : veraState === 'sensing' ? 'arc' : 'mercury';

  return (
    <div className="absolute inset-0 top-[52px] overflow-y-auto p-4">
      <div className="flex flex-col gap-3">

        {/* L5 — Allocator */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-1">allocator</div>
          <div className="flex items-center gap-3 text-mercury-400">
            <StatusDot color={veraColor} glow title={veraState} />
            <span>vera: {veraState} · {triggersToday} trigger(s) today</span>
            <span className="text-mercury-600">
              · docs/TODO.md {todoUpdatedAt ? `updated ${new Date(todoUpdatedAt).toLocaleDateString()}` : 'not found'}
            </span>
          </div>
        </section>

        {/* L4 — Streams */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-2">streams (net)</div>
          {streamsError && <div className="text-ember-400">unavailable</div>}
          {!streamsError && !streams && <div className="text-mercury-600">loading…</div>}
          {!streamsError && streams && (
            <div className="flex flex-wrap gap-2">
              {Object.entries(streams.streams).map(([name, entry]) => (
                <div
                  key={name}
                  onClick={name === 'products' ? openProductDetail : undefined}
                  className={`rounded-lg bg-white/[0.03] px-3 py-2 ${name === 'products' ? 'cursor-pointer hover:bg-white/[0.06]' : ''}`}
                >
                  <div className="text-mercury-300">{name}</div>
                  <div className="text-[10px] text-mercury-500">
                    30d {fmt(entry['30d'].net)} · ytd {fmt(entry.ytd.net)} · life {fmt(entry.lifetime.net)}
                  </div>
                </div>
              ))}
            </div>
          )}
          {productOpen && (
            <div className="mt-2 rounded-lg bg-white/[0.03] px-3 py-2 text-[10px] text-mercury-400">
              {!productDetail && 'loading…'}
              {productDetail && !productDetail.ga4 && productDetail.sales.length === 0 && 'no GA4 snapshot or sales yet'}
              {productDetail?.ga4 && (
                <div>
                  ga4: {productDetail.ga4.sessions} sessions · {productDetail.ga4.pageviews} pageviews
                  ({productDetail.ga4.period_days}d, fetched {productDetail.ga4.fetched_at})
                </div>
              )}
              {productDetail && productDetail.sales.length > 0 && (
                <div>{productDetail.sales.length} sale(s) recorded</div>
              )}
            </div>
          )}
        </section>

        {/* L3 — Pipeline stages */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-2">pipeline</div>
          <div className="flex items-center gap-2 overflow-x-auto text-mercury-400">
            {['sense', 'qualify', 'produce'].map((stage) => (
              <div key={stage} className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">{stage}</div>
            ))}
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">
              approve {pendingCount !== null && <span className="text-volt-400">({pendingCount})</span>}
            </div>
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">deliver</div>
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">
              bill→ledger {streams && <span className="text-arc-400">({fmt(streams.total?.lifetime.net ?? 0)})</span>}
            </div>
          </div>
        </section>

        {/* L2 — Substrate (agents) */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <button
            type="button"
            onClick={() => setSubstrateOpen((o) => !o)}
            className="label-mercurial mb-2 block text-left"
          >
            substrate — {agents.length} agents · {activeCount} active {substrateOpen ? '▾' : '▸'}
          </button>
          {substrateOpen && (
            <ul className="flex max-h-64 flex-col gap-1 overflow-y-auto">
              {[...agents].sort((a, b) => a.id.localeCompare(b.id)).map((a) => {
                const chain = chains[a.id];
                const lastOp = chain?.ops[chain.ops.length - 1] ?? 'idle';
                const active = chain?.lastEventAt && now - new Date(chain.lastEventAt).getTime() < ACTIVE_WINDOW_MS;
                return (
                  <li key={a.id} className="flex items-center gap-2 text-mercury-500">
                    <StatusDot color={active ? 'arc' : 'mercury'} glow={!!active} />
                    <span className="text-mercury-300">{a.id}</span>
                    <span className="text-[10px] text-mercury-600">{lastOp}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* L1 — Clock */}
        <section className="glass rounded-lg px-4 py-3 text-xs text-mercury-500">
          <div className="label-mercurial mb-1">clock</div>
          cron → vera → triggers → agents → logs · last pass {lastPass ? new Date(lastPass).toLocaleTimeString() : 'never'}
        </section>

      </div>
    </div>
  );
});
```

- [ ] **Step 2: Wire it into `AutomationCanvas.tsx`**

Add the import near the top (where `N8nPanel`'s import lives):

```typescript
import { PipelineCanvas } from './PipelineCanvas';
```

Replace the placeholder render branch from Task 4, Step 4:

```tsx
      {mode === 'pipeline' && <PipelineCanvas />}
```

- [ ] **Step 3: Verify manually**

Run: `cd workspace/mercurial_dashboard && npm run bridge` (terminal 1), `npm run dev` (terminal 2), open the dashboard, go to Automation → confirm `pipeline` is the default mode and all 5 bands render. Click the `products` stream card — confirm the GA4/sales detail panel opens and loads. Click the substrate header — confirm the agent list expands/collapses. Switch to `rules` and `n8n` modes — confirm both are unaffected.

- [ ] **Step 4: Commit**

```bash
git add workspace/mercurial_dashboard/src/components/canvas/PipelineCanvas.tsx workspace/mercurial_dashboard/src/components/canvas/AutomationCanvas.tsx
git commit -m "feat(mercurial-dashboard): add PipelineCanvas — 5-layer money-pipeline view"
```

---

## Task 6: Wire the new backend test into `npm test`, final full-suite check

**Files:**
- Modify: `workspace/mercurial_dashboard/package.json`

- [ ] **Step 1: Add the new test glob**

Change:
```json
    "test": "node --test tests/kanban/*.test.mjs tests/n8n/*.test.mjs",
```
to:
```json
    "test": "node --test tests/kanban/*.test.mjs tests/n8n/*.test.mjs tests/finance/*.test.mjs",
```

- [ ] **Step 2: Run the full suite**

Run: `cd workspace/mercurial_dashboard && npm test`
Expected: all suites pass, including the 5 new finance tests.

- [ ] **Step 3: Run the build**

Run: `cd workspace/mercurial_dashboard && npm run build`
Expected: `tsc -b && vite build` succeeds with no type errors.

- [ ] **Step 4: Commit**

```bash
git add workspace/mercurial_dashboard/package.json
git commit -m "test(mercurial-dashboard): run finance.mjs tests as part of npm test"
```

---

## Self-Review Notes

- **Spec coverage:** Allocator (Task 5 §1) · Streams + product detail-on-click (Task 5 §2, Task 1/2/3) · Pipeline stages + Approve count reuse (Task 5 §3) · Substrate collapsed/expand reusing store data (Task 5 §4) · Clock (Task 5 §5) · data-driven stream cards, no hardcoded list (Task 5 renders `Object.entries(streams.streams)`) · fail-soft error handling (Task 1/2 empty-shape returns, Task 5 `streamsError` state) · rename not a parallel addition (Task 4 deletes `SignalChainCanvas.tsx`) — all spec sections have a task.
- **Type consistency:** `StreamsResponse`/`StreamEntry`/`StreamWindow` (Task 5) match the exact shape `getFinanceStreams` (Task 1) returns and `ledger.py`'s `build_report()` produces (`30d`/`ytd`/`lifetime` × `revenue`/`expected`/`cost`/`net`) — verified against the real `streams_pnl.json` output. `SaleRecord`/`Ga4Snapshot` (Task 5) match `payhip_webhook.py`'s sale dict and the real `ga4_*.json` fields exactly, not assumed.
- **No placeholders:** every step has runnable code; no "add error handling" or "similar to Task N" steps remain.
