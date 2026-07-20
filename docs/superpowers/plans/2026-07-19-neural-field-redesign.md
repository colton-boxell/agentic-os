# Neural Field Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the bland single-orb hub with a GPU-rendered 3D neural field — a pointillist constellation of agents/automations clustered by project, circuit traces whose weight encodes rolling usage (myelination), event-driven electric arcs on active sessions, and a literal iris whose gaze tracks a convolutional focus of activity — with the old orb retained as a toggle fallback.

**Architecture:** New pure-logic modules (layout, weights, focus, usage counting) are TDD'd under `node --test`. The visual layer is react-three-fiber components inside a lazy-loaded `<Canvas>` with a bloom pass, driven from the existing zustand store + SSE stream via `useFrame`. A `hubMode` store flag toggles between the 3D field and the retained `NeuralHub` orb.

**Tech Stack:** React 18, Vite 5, TypeScript 5.6, zustand, framer-motion (existing); **new:** three, @react-three/fiber, @react-three/drei, @react-three/postprocessing, postprocessing. Tests: `node --test`.

## Global Constraints

- **Keep the orb.** `src/components/hub/NeuralHub.tsx` is NOT deleted; it is the fallback selected by `hubMode === 'orb'`.
- **Lazy-load three.js.** `NeuralField` is `React.lazy`; the orb path must never pull three.js into the bundle.
- **Fixed camera.** Gentle idle drift only — no OrbitControls / user camera.
- **Real state only.** Every visual encodes real data (manifest, `/api/usage`, SSE). Ambient shimmer is subordinate to event-driven arcs.
- **Stay in the token system.** Colors from `src/theme/tokens` (`arc`/`volt`/`mercury`/`abyss`, `stateColor`, `stateGlow`). No new palette.
- **Motion outside React render.** Animate in `useFrame`/refs, never React state, in the 3D layer.
- **Windows:** usage window = **30 days**; recency decay **τ ≈ 7 days**.
- **Test runner:** `node --test` (as in `tests/kanban/`). Pure logic lives in framework-free modules so it is testable without a DOM/WebGL.
- **Performance:** all points in ONE instanced `THREE.Points` draw call; one bloom pass; cap concurrent electric bolts via a ring buffer.

All paths below are relative to `workspace/mercurial_dashboard/`.

---

### Task 1: Add the 3D dependencies

**Files:**
- Modify: `package.json`

**Interfaces:**
- Produces: `three`, `@react-three/fiber`, `@react-three/drei`, `@react-three/postprocessing`, `postprocessing`, `@types/three` available to import.

- [ ] **Step 1: Install**

```bash
cd workspace/mercurial_dashboard
npm install three@^0.169.0 @react-three/fiber@^8.17.0 @react-three/drei@^9.114.0 @react-three/postprocessing@^2.16.0 postprocessing@^6.36.0
npm install -D @types/three@^0.169.0
```

- [ ] **Step 2: Verify the existing build still passes**

```bash
npm run build
```
Expected: `tsc -b && vite build` completes with no errors (three.js is not imported anywhere yet, so this only proves the deps resolve and don't break the toolchain).

- [ ] **Step 3: Commit**

```bash
git add package.json package-lock.json
git commit -m "build(dashboard): add react-three-fiber + bloom stack for neural field"
```

---

### Task 2: `/api/usage` endpoint — per-agent rolling log counts

**Files:**
- Create: `server/usage.mjs` (pure counting logic)
- Modify: `server/agentic-bridge.mjs` (wire the route + 60s cache)
- Test: `tests/usage/usage.test.mjs`

**Interfaces:**
- Produces: `countUsage(agents, now, windowDays)` → `{ window_days, usage: [{ agentId, count, lastTs }] }`; and `GET /api/usage` returning that JSON.

- [ ] **Step 1: Write the failing test**

`tests/usage/usage.test.mjs`:
```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countLinesInWindow } from '../../server/usage.mjs';

test('counts only log lines within the window', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const lines = [
    '2026-07-18T10:00:00Z INFO ran',   // in window
    '2026-07-01T10:00:00Z INFO ran',   // in window (18 days)
    '2026-05-01T10:00:00Z INFO ran',   // out (79 days)
    'garbage-no-timestamp',            // ignored
  ];
  const { count, lastTs } = countLinesInWindow(lines, now, 30);
  assert.equal(count, 2);
  assert.equal(lastTs, '2026-07-18T10:00:00Z');
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/usage/`
Expected: FAIL (`usage.mjs` not found).

- [ ] **Step 3: Implement the counting module**

`server/usage.mjs`:
```js
import { readFile } from 'node:fs/promises';

const TS_RE = /(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)/;

/** Count log lines whose leading ISO timestamp is within windowDays of now. */
export function countLinesInWindow(lines, now, windowDays) {
  const cutoff = now - windowDays * 86400_000;
  let count = 0;
  let lastTs = null;
  for (const line of lines) {
    const m = TS_RE.exec(line);
    if (!m) continue;
    const t = Date.parse(m[1]);
    if (Number.isNaN(t) || t < cutoff) continue;
    count += 1;
    if (!lastTs || t > Date.parse(lastTs)) lastTs = m[1];
  }
  return { count, lastTs };
}

/** Build the /api/usage payload from manifest agents (each may have automation.log). */
export async function countUsage(agents, now, windowDays, osRoot) {
  const usage = [];
  for (const [agentId, a] of Object.entries(agents)) {
    const rel = a?.automation?.log;
    if (!rel) continue;
    const path = rel.startsWith('/') ? rel : `${osRoot}/${rel}`;
    let lines = [];
    try {
      lines = (await readFile(path, 'utf8')).split('\n');
    } catch {
      // no log yet → count 0
    }
    const { count, lastTs } = countLinesInWindow(lines, now, windowDays);
    usage.push({ agentId, count, lastTs });
  }
  return { window_days: windowDays, usage };
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test tests/usage/`
Expected: PASS.

- [ ] **Step 5: Wire the route with a 60s cache**

In `server/agentic-bridge.mjs`, near the other `/api/*` handlers, add:
```js
import { countUsage } from './usage.mjs';

let _usageCache = { at: 0, body: null };
async function handleUsage(res, manifest, osRoot) {
  const nowMs = Date.now();
  if (!_usageCache.body || nowMs - _usageCache.at > 60_000) {
    _usageCache = { at: nowMs, body: await countUsage(manifest.agents ?? {}, nowMs, 30, osRoot) };
  }
  res.writeHead(200, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(_usageCache.body));
}
```
Route it where the existing `/api/agents` / `/api/manifest` routes are dispatched: `if (url === '/api/usage') return handleUsage(res, manifest, OS_ROOT);` (reuse whatever `manifest` object and OS-root constant that file already loads for `/api/manifest`).

- [ ] **Step 6: Manually verify the live route**

```bash
node server/agentic-bridge.mjs &   # or however the bridge is normally started
curl -s http://127.0.0.1:8787/api/usage | head -c 400; echo
kill %1
```
Expected: JSON `{ "window_days": 30, "usage": [ { "agentId": ..., "count": N, "lastTs": ... } ] }`. (Port per `memory/reference_dashboard_ops.md`.)

- [ ] **Step 7: Commit**

```bash
git add server/usage.mjs server/agentic-bridge.mjs tests/usage/usage.test.mjs
git commit -m "feat(bridge): /api/usage — 30-day per-agent log-activity counts"
```

---

### Task 3: `clusterLayout` — agents → 3D positions by project

**Files:**
- Create: `src/components/hub/NeuralField/clusterLayout.ts`
- Test: `tests/neuralfield/clusterLayout.test.mjs`

**Interfaces:**
- Consumes: `AgentInfo[]` (adds `project` via the manifest; extend `AgentInfo` if `project` is not yet typed).
- Produces: `layout(agents): LaidOutNode[]` where `LaidOutNode = { id, kind: 'agent'|'automation', project, pos: [x,y,z], parentId?: string }`.

- [ ] **Step 1: Ensure `project` and `automation` are on the agent type**

In `src/state/store.ts`, extend `AgentInfo`:
```ts
export interface AgentInfo {
  id: string;
  name: string;
  role: string;
  status: string;
  schedule?: string;
  soul?: string;
  boundaries?: string[];
  project?: string;                 // manifest cluster key
  hasAutomation?: boolean;          // derived: manifest agent had an automation block
}
```
(The bridge's `/api/manifest` already returns `project`; ensure `hasAutomation` is set where agents are normalized, or derive it in `layout` from a passed flag.)

- [ ] **Step 2: Write the failing test**

`tests/neuralfield/clusterLayout.test.mjs`:
```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { layout } from '../../src/components/hub/NeuralField/clusterLayout.ts';

const agents = [
  { id: 'career.jordan', project: 'career', hasAutomation: true },
  { id: 'career.priya',  project: 'career', hasAutomation: true },
  { id: 'trading.counsel', project: 'trading', hasAutomation: false },
];

test('one cluster per project, deterministic', () => {
  const a = layout(agents);
  const b = layout(agents);
  assert.deepEqual(a, b);                                   // deterministic
  const projects = new Set(a.filter(n => n.kind === 'agent').map(n => n.project));
  assert.deepEqual([...projects].sort(), ['career', 'trading']);
});

test('automation node nests under its agent', () => {
  const nodes = layout(agents);
  const autos = nodes.filter(n => n.kind === 'automation');
  assert.equal(autos.length, 2);                            // only the two with hasAutomation
  assert.ok(autos.every(n => n.parentId && n.parentId.startsWith('career')));
});
```
> Note: if `node --test` cannot import `.ts` directly in this repo, compile via `tsc` first or rename the pure module to `.mjs`. Confirm which by running Step 3 once; keep the module framework-free either way.

- [ ] **Step 3: Run test to verify it fails**

Run: `node --test tests/neuralfield/`
Expected: FAIL (`layout` not defined).

- [ ] **Step 4: Implement the layout**

`src/components/hub/NeuralField/clusterLayout.ts`:
```ts
export interface LaidOutNode {
  id: string;
  kind: 'agent' | 'automation';
  project: string;
  pos: [number, number, number];
  parentId?: string;
}

interface LayoutAgent { id: string; project?: string; hasAutomation?: boolean }

// Deterministic hash → 0..1, so layout is stable across renders/sessions.
function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10000) / 10000;
}

const CLUSTER_RADIUS = 6;   // distance of a cluster centre from Vera
const AGENT_SPREAD = 1.6;   // agent scatter within a cluster
const DOME = 0.35;          // z lift so clusters sit on a shallow dome

export function layout(agents: LayoutAgent[]): LaidOutNode[] {
  const projects = [...new Set(agents.map(a => a.project ?? 'unassigned'))].sort();
  const centres = new Map<string, [number, number, number]>();
  projects.forEach((p, i) => {
    const ang = (i / projects.length) * Math.PI * 2;
    centres.set(p, [Math.cos(ang) * CLUSTER_RADIUS, Math.sin(ang) * CLUSTER_RADIUS, -CLUSTER_RADIUS * DOME]);
  });

  const nodes: LaidOutNode[] = [];
  for (const a of agents) {
    const project = a.project ?? 'unassigned';
    const [cx, cy, cz] = centres.get(project)!;
    const jx = (hash01(a.id + 'x') - 0.5) * 2 * AGENT_SPREAD;
    const jy = (hash01(a.id + 'y') - 0.5) * 2 * AGENT_SPREAD;
    const pos: [number, number, number] = [cx + jx, cy + jy, cz + (hash01(a.id) - 0.5)];
    nodes.push({ id: a.id, kind: 'agent', project, pos });
    if (a.hasAutomation) {
      nodes.push({
        id: `${a.id}:auto`, kind: 'automation', project, parentId: a.id,
        pos: [pos[0] + 0.5, pos[1] - 0.5, pos[2] + 0.2],
      });
    }
  }
  return nodes;
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `node --test tests/neuralfield/`
Expected: PASS (both tests).

- [ ] **Step 6: Commit**

```bash
git add src/components/hub/NeuralField/clusterLayout.ts src/state/store.ts tests/neuralfield/clusterLayout.test.mjs
git commit -m "feat(neuralfield): deterministic project-clustered 3D layout"
```

---

### Task 4: `weights` — usage → myelination weight (log-scale + decay)

**Files:**
- Create: `src/components/hub/NeuralField/weights.ts`
- Create: `src/components/hub/NeuralField/useUsageWeights.ts`
- Test: `tests/neuralfield/weights.test.mjs`

**Interfaces:**
- Produces: `computeWeights(usage, now)` → `Map<agentId, number>` normalized 0..1; and hook `useUsageWeights(): Map<string, number>` that polls `/api/usage` every 60s.

- [ ] **Step 1: Write the failing test**

`tests/neuralfield/weights.test.mjs`:
```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { computeWeights } from '../../src/components/hub/NeuralField/weights.ts';

test('busier + more recent agent gets the higher weight, normalized to 1', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const usage = [
    { agentId: 'hot',  count: 100, lastTs: '2026-07-18T00:00:00Z' }, // recent, busy
    { agentId: 'cold', count: 2,   lastTs: '2026-06-01T00:00:00Z' }, // old, quiet
  ];
  const w = computeWeights(usage, now);
  assert.ok(w.get('hot') > w.get('cold'));
  assert.equal(Math.max(...w.values()), 1);   // normalized
  assert.ok(w.get('cold') >= 0);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/neuralfield/weights.test.mjs`
Expected: FAIL.

- [ ] **Step 3: Implement**

`src/components/hub/NeuralField/weights.ts`:
```ts
export interface UsageRow { agentId: string; count: number; lastTs: string | null }

const TAU_MS = 7 * 86400_000;  // recency decay τ ≈ 7 days

export function computeWeights(usage: UsageRow[], now: number): Map<string, number> {
  const raw = new Map<string, number>();
  for (const u of usage) {
    const recency = u.lastTs ? Math.exp(-(now - Date.parse(u.lastTs)) / TAU_MS) : 0;
    raw.set(u.agentId, Math.log1p(Math.max(0, u.count)) * recency);
  }
  const max = Math.max(1e-9, ...raw.values());
  const out = new Map<string, number>();
  for (const [k, v] of raw) out.set(k, v / max);
  return out;
}
```

`src/components/hub/NeuralField/useUsageWeights.ts`:
```ts
import { useEffect, useRef, useState } from 'react';
import { computeWeights, type UsageRow } from './weights';

export function useUsageWeights(): Map<string, number> {
  const [weights, setWeights] = useState<Map<string, number>>(new Map());
  const timer = useRef<number>();
  useEffect(() => {
    let closed = false;
    const poll = () =>
      fetch('/api/usage').then(r => r.json())
        .then((d: { usage: UsageRow[] }) => !closed && setWeights(computeWeights(d.usage ?? [], Date.now())))
        .catch(() => undefined);
    poll();
    timer.current = window.setInterval(poll, 60_000);
    return () => { closed = true; window.clearInterval(timer.current); };
  }, []);
  return weights;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test tests/neuralfield/weights.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/components/hub/NeuralField/weights.ts src/components/hub/NeuralField/useUsageWeights.ts tests/neuralfield/weights.test.mjs
git commit -m "feat(neuralfield): log-scaled recency-decayed usage weights"
```

---

### Task 5: `mindsEyeFocus` — convolutional gaze math

**Files:**
- Create: `src/components/hub/NeuralField/mindsEyeFocus.ts`
- Test: `tests/neuralfield/mindsEyeFocus.test.mjs`

**Interfaces:**
- Produces:
  - `class HeatField` with `deposit(nodeId, amount)`, `decay(dtSeconds)`, and `focus(nodes): { center: [x,y,z], intensity: number }`.
  - Gaussian neighbour spread (the "convolution") applied inside `focus`.

- [ ] **Step 1: Write the failing test**

`tests/neuralfield/mindsEyeFocus.test.mjs`:
```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { HeatField } from '../../src/components/hub/NeuralField/mindsEyeFocus.ts';

const nodes = [
  { id: 'a', pos: [ 5, 0, 0] },
  { id: 'b', pos: [-5, 0, 0] },
];

test('focus points toward the hottest region', () => {
  const hf = new HeatField();
  hf.deposit('a', 1);
  const { center, intensity } = hf.focus(nodes);
  assert.ok(center[0] > 0, 'focus x should lean toward node a (+x)');
  assert.ok(intensity > 0);
});

test('decay reduces intensity toward zero', () => {
  const hf = new HeatField();
  hf.deposit('a', 1);
  hf.decay(100);                       // long dt
  const { intensity } = hf.focus(nodes);
  assert.ok(intensity < 0.01);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `node --test tests/neuralfield/mindsEyeFocus.test.mjs`
Expected: FAIL.

- [ ] **Step 3: Implement**

`src/components/hub/NeuralField/mindsEyeFocus.ts`:
```ts
type Vec3 = [number, number, number];
interface FocusNode { id: string; pos: Vec3 }

const DECAY_PER_SEC = 0.6;   // heat half-lifes in ~1.2s
const KERNEL_SIGMA = 3;      // Gaussian spread radius (world units) — the "conv" kernel

export class HeatField {
  private heat = new Map<string, number>();

  deposit(nodeId: string, amount: number) {
    this.heat.set(nodeId, (this.heat.get(nodeId) ?? 0) + amount);
  }

  decay(dtSeconds: number) {
    const k = Math.exp(-DECAY_PER_SEC * dtSeconds);
    for (const [id, h] of this.heat) {
      const nv = h * k;
      if (nv < 1e-4) this.heat.delete(id); else this.heat.set(id, nv);
    }
  }

  /** Gaussian-convolve heat across neighbours, return heat-weighted centroid. */
  focus(nodes: FocusNode[]): { center: Vec3; intensity: number } {
    const byId = new Map(nodes.map(n => [n.id, n]));
    // Spread each node's heat to neighbours via a Gaussian kernel.
    const smeared = new Map<string, number>();
    for (const [id, h] of this.heat) {
      const src = byId.get(id); if (!src) continue;
      for (const n of nodes) {
        const dx = n.pos[0] - src.pos[0], dy = n.pos[1] - src.pos[1], dz = n.pos[2] - src.pos[2];
        const d2 = dx*dx + dy*dy + dz*dz;
        const w = Math.exp(-d2 / (2 * KERNEL_SIGMA * KERNEL_SIGMA));
        smeared.set(n.id, (smeared.get(n.id) ?? 0) + h * w);
      }
    }
    let sx = 0, sy = 0, sz = 0, tot = 0;
    for (const [id, h] of smeared) {
      const n = byId.get(id)!;
      sx += n.pos[0] * h; sy += n.pos[1] * h; sz += n.pos[2] * h; tot += h;
    }
    if (tot < 1e-6) return { center: [0, 0, 0], intensity: 0 };
    return { center: [sx/tot, sy/tot, sz/tot], intensity: Math.min(1, tot) };
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `node --test tests/neuralfield/mindsEyeFocus.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/components/hub/NeuralField/mindsEyeFocus.ts tests/neuralfield/mindsEyeFocus.test.mjs
git commit -m "feat(neuralfield): convolutional mind's-eye focus math"
```

---

### Task 6: `hubMode` toggle + lazy mount (orb fallback)

**Files:**
- Modify: `src/state/store.ts` (add UISlice `hubMode`)
- Create: `src/components/hub/HubSwitch.tsx`
- Modify: `src/App.tsx:5,219`

**Interfaces:**
- Consumes: nothing from later tasks — mounts a placeholder `NeuralField` until Task 11 fills it in.
- Produces: `HubSwitch` renders `NeuralHub` when `hubMode==='orb'`, else lazy `NeuralField`.

- [ ] **Step 1: Add `hubMode` to the store (persisted)**

In `src/state/store.ts` `UISlice`, add:
```ts
  hubMode: '3d' | 'orb';
  setHubMode: (m: '3d' | 'orb') => void;
```
and in the store creator:
```ts
  hubMode: (localStorage.getItem('hubMode') as '3d' | 'orb') ?? '3d',
  setHubMode: (m) => { localStorage.setItem('hubMode', m); set({ hubMode: m }); },
```

- [ ] **Step 2: Create a minimal `NeuralField` placeholder** so the lazy import resolves

`src/components/hub/NeuralField/NeuralField.tsx`:
```tsx
// Placeholder — real R3F scene assembled in Task 11.
export default function NeuralField() {
  return <div className="flex h-64 items-center justify-center text-mercury-500">neural field…</div>;
}
```

- [ ] **Step 3: Create the switch**

`src/components/hub/HubSwitch.tsx`:
```tsx
import { Suspense, lazy } from 'react';
import { useMercurial } from '../../state/store';
import { NeuralHub } from './NeuralHub';

const NeuralField = lazy(() => import('./NeuralField/NeuralField'));

export function HubSwitch() {
  const hubMode = useMercurial((s) => s.hubMode);
  const setHubMode = useMercurial((s) => s.setHubMode);
  return (
    <div className="relative">
      <button
        onClick={() => setHubMode(hubMode === '3d' ? 'orb' : '3d')}
        className="absolute right-3 top-3 z-20 rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-[10px] font-light text-mercury-500 hover:text-mercury-300"
        title="toggle 3D field / orb"
      >
        {hubMode === '3d' ? 'orb' : '3d'}
      </button>
      {hubMode === 'orb'
        ? <NeuralHub />
        : <Suspense fallback={<NeuralHub />}><NeuralField /></Suspense>}
    </div>
  );
}
```

- [ ] **Step 4: Mount it in App**

In `src/App.tsx`: change the import on line 5 from `NeuralHub` to `HubSwitch` (`import { HubSwitch } from './components/hub/HubSwitch';`) and replace `<NeuralHub />` on line 219 with `<HubSwitch />`.

- [ ] **Step 5: Verify build + toggle**

```bash
npm run build && npm run dev
```
Expected: build passes; the hub shows the placeholder in `3d` mode and the real orb after clicking the toggle; refresh preserves the choice (localStorage). Confirm in devtools Network that `three` chunk loads only in `3d` mode.

- [ ] **Step 6: Commit**

```bash
git add src/state/store.ts src/components/hub/HubSwitch.tsx src/components/hub/NeuralField/NeuralField.tsx src/App.tsx
git commit -m "feat(hub): hubMode toggle with lazy 3D field and orb fallback"
```

---

### Task 7: `NodeField` — instanced pointillist nodes

**Files:**
- Create: `src/components/hub/NeuralField/NodeField.tsx`

**Interfaces:**
- Consumes: `LaidOutNode[]` (Task 3), `Map<id,weight>` (Task 4).
- Produces: `<NodeField nodes weights />` — one instanced `THREE.Points` object; point size/brightness scales with weight.

- [ ] **Step 1: Implement the instanced points**

`src/components/hub/NeuralField/NodeField.tsx`:
```tsx
import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { LaidOutNode } from './clusterLayout';

export function NodeField({ nodes, weights }: { nodes: LaidOutNode[]; weights: Map<string, number> }) {
  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(nodes.length * 3);
    nodes.forEach((n, i) => { pos[i*3] = n.pos[0]; pos[i*3+1] = n.pos[1]; pos[i*3+2] = n.pos[2]; });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aWeight', new THREE.BufferAttribute(new Float32Array(nodes.length), 1));
    return g;
  }, [nodes]);

  const ref = useRef<THREE.Points>(null);
  useFrame(() => {
    const attr = geom.getAttribute('aWeight') as THREE.BufferAttribute;
    nodes.forEach((n, i) => {
      const target = (n.kind === 'automation' ? 0.5 : 1) * (weights.get(n.id.replace(/:auto$/, '')) ?? 0.05);
      attr.array[i] += (target - attr.array[i]) * 0.08;   // spring-ease toward weight
    });
    attr.needsUpdate = true;
  });

  const material = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color('#5b8cff') } },
    vertexShader: `
      attribute float aWeight; varying float vW;
      void main(){ vW=aWeight;
        vec4 mv=modelViewMatrix*vec4(position,1.0);
        gl_PointSize=(4.0+aWeight*22.0)*(1.0/-mv.z)*40.0;
        gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `
      varying float vW; uniform vec3 uColor;
      void main(){ vec2 d=gl_PointCoord-0.5; float r=length(d);
        float a=smoothstep(0.5,0.0,r)*(0.25+vW*0.75);
        gl_FragColor=vec4(uColor*(0.6+vW),a); }`,
  }), []);

  return <points ref={ref} geometry={geom} material={material} />;
}
```
> Extension note: colour per project cluster by adding an `aColor` attribute keyed off `node.project` → token colours. Baseline uses one arc-blue; tune after the scene is visible.

- [ ] **Step 2: Verify it compiles into the scene**

Deferred to Task 11's visual smoke (NodeField has no standalone test — it is a GPU view). Confirm `npm run build` passes after Task 11 wires it.

- [ ] **Step 3: Commit**

```bash
git add src/components/hub/NeuralField/NodeField.tsx
git commit -m "feat(neuralfield): instanced pointillist node field (weight-scaled)"
```

---

### Task 8: `TraceLines` — myelinating circuit traces

**Files:**
- Create: `src/components/hub/NeuralField/TraceLines.tsx`

**Interfaces:**
- Consumes: `LaidOutNode[]`, `Map<id,weight>`.
- Produces: `<TraceLines nodes weights />` — line segments Vera(origin)→agent and agent→automation; per-trace opacity/emissive scales with weight.

- [ ] **Step 1: Implement**

`src/components/hub/NeuralField/TraceLines.tsx`:
```tsx
import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { LaidOutNode } from './clusterLayout';

export function TraceLines({ nodes, weights }: { nodes: LaidOutNode[]; weights: Map<string, number> }) {
  const byId = useMemo(() => new Map(nodes.map(n => [n.id, n])), [nodes]);
  const segments = useMemo(() => {
    const segs: { id: string; a: [number,number,number]; b: [number,number,number] }[] = [];
    for (const n of nodes) {
      if (n.kind === 'agent') segs.push({ id: n.id, a: [0,0,0], b: n.pos });
      else if (n.parentId && byId.get(n.parentId)) segs.push({ id: n.id, a: byId.get(n.parentId)!.pos, b: n.pos });
    }
    return segs;
  }, [nodes, byId]);

  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(segments.length * 6);
    segments.forEach((s, i) => { pos.set([...s.a, ...s.b], i*6); });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aWeight', new THREE.BufferAttribute(new Float32Array(segments.length * 2), 1));
    return g;
  }, [segments]);

  useFrame(() => {
    const attr = geom.getAttribute('aWeight') as THREE.BufferAttribute;
    segments.forEach((s, i) => {
      const target = weights.get(s.id.replace(/:auto$/, '')) ?? 0.05;
      attr.array[i*2]   += (target - attr.array[i*2]) * 0.06;
      attr.array[i*2+1]  = attr.array[i*2];
    });
    attr.needsUpdate = true;
  });

  const material = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color('#5b8cff') } },
    vertexShader: `attribute float aWeight; varying float vW;
      void main(){ vW=aWeight; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);} `,
    fragmentShader: `varying float vW; uniform vec3 uColor;
      void main(){ gl_FragColor=vec4(uColor*(0.5+vW),0.08+vW*0.6); }`,
  }), []);

  return <lineSegments geometry={geom} material={material} />;
}
```
> Note: line width is 1px in WebGL regardless of setting; the *perceived* thickness comes from opacity + the bloom pass. Heavier "arteries" read as brighter, which bloom blooms wider. If true varying thickness is wanted later, swap to `meshline`/tube geometry.

- [ ] **Step 2: Commit**

```bash
git add src/components/hub/NeuralField/TraceLines.tsx
git commit -m "feat(neuralfield): weight-driven circuit traces (myelination via bloom)"
```

---

### Task 9: `IrisCore` — the literal mind's-eye

**Files:**
- Create: `src/components/hub/NeuralField/IrisCore.tsx`

**Interfaces:**
- Consumes: a focus `THREE.Vector3` ref and an `intensity` ref driven by Task 11's `useFrame`.
- Produces: `<IrisCore focusRef intensityRef />` — an eye that rotates toward focus; pupil scales with intensity.

- [ ] **Step 1: Implement**

`src/components/hub/NeuralField/IrisCore.tsx`:
```tsx
import { useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

export function IrisCore({ focusRef, intensityRef }: {
  focusRef: React.MutableRefObject<THREE.Vector3>;
  intensityRef: React.MutableRefObject<number>;
}) {
  const eye = useRef<THREE.Group>(null);
  const pupil = useRef<THREE.Mesh>(null);
  const tmp = new THREE.Vector3();

  useFrame(() => {
    if (eye.current) {
      // Saccade: ease the eyeball's look-at toward the focus point.
      tmp.copy(focusRef.current);
      const q = eye.current.quaternion.clone();
      eye.current.lookAt(tmp);
      eye.current.quaternion.slerp(q, 0.85);      // 0.85 = smooth, visible saccade
    }
    if (pupil.current) {
      const s = 0.4 + intensityRef.current * 0.6; // dilation
      pupil.current.scale.setScalar(s + (pupil.current.scale.x - s) * 0.8);
    }
  });

  return (
    <group ref={eye}>
      {/* sclera / iris disc */}
      <mesh>
        <circleGeometry args={[1.6, 64]} />
        <meshBasicMaterial color="#0b0b12" transparent opacity={0.9} />
      </mesh>
      <mesh position={[0, 0, 0.01]}>
        <ringGeometry args={[0.6, 1.5, 64]} />
        <meshBasicMaterial color="#5b8cff" transparent opacity={0.5} />
      </mesh>
      {/* pupil */}
      <mesh ref={pupil} position={[0, 0, 0.02]}>
        <circleGeometry args={[0.5, 48]} />
        <meshBasicMaterial color="#e8ecff" />
      </mesh>
    </group>
  );
}
```
> Extension note: layer this over the existing `LiquidCore` (kept as the molten backdrop). Colour from `stateColor[veraState]` once wired in Task 11.

- [ ] **Step 2: Commit**

```bash
git add src/components/hub/NeuralField/IrisCore.tsx
git commit -m "feat(neuralfield): literal iris that saccades to the focus + dilates"
```

---

### Task 10: `ElectricArc` — event-driven bolts (ring-buffer capped)

**Files:**
- Create: `src/components/hub/NeuralField/ElectricArc.tsx`

**Interfaces:**
- Consumes: an imperative `spawn(from, to, color)` handle called by Task 11 on SSE `log_line`.
- Produces: `<ArcLayer ref />` exposing `spawn`; renders ≤ N concurrent jittered bolts, each fading over ~0.6s.

- [ ] **Step 1: Implement**

`src/components/hub/NeuralField/ElectricArc.tsx`:
```tsx
import { forwardRef, useImperativeHandle, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

const MAX_BOLTS = 12;   // ring-buffer cap → no arc storm
interface Bolt { id: number; pts: THREE.Vector3[]; color: THREE.Color; born: number }
export interface ArcHandle { spawn: (from: [number,number,number], to: [number,number,number], color: string) => void; }

function jitteredPath(a: THREE.Vector3, b: THREE.Vector3, segs = 10): THREE.Vector3[] {
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const p = a.clone().lerp(b, t);
    if (i > 0 && i < segs) { p.x += (Math.random()-0.5)*0.5; p.y += (Math.random()-0.5)*0.5; p.z += (Math.random()-0.5)*0.5; }
    pts.push(p);
  }
  return pts;
}

export const ArcLayer = forwardRef<ArcHandle>(function ArcLayer(_props, ref) {
  const bolts = useRef<Bolt[]>([]);
  const idc = useRef(0);
  const [, force] = useState(0);

  useImperativeHandle(ref, () => ({
    spawn: (from, to, color) => {
      const b: Bolt = { id: idc.current++, pts: jitteredPath(new THREE.Vector3(...from), new THREE.Vector3(...to)), color: new THREE.Color(color), born: performance.now() };
      bolts.current.push(b);
      if (bolts.current.length > MAX_BOLTS) bolts.current.shift();  // ring buffer
      force(n => n + 1);
    },
  }), []);

  useFrame(() => {
    const now = performance.now();
    const before = bolts.current.length;
    bolts.current = bolts.current.filter(b => now - b.born < 600);
    if (bolts.current.length !== before) force(n => n + 1);
  });

  return (
    <group>
      {bolts.current.map(b => {
        const g = new THREE.BufferGeometry().setFromPoints(b.pts);
        const life = 1 - (performance.now() - b.born) / 600;
        return (
          <line key={b.id} geometry={g}>
            <lineBasicMaterial color={b.color} transparent opacity={Math.max(0, life)} blending={THREE.AdditiveBlending} depthWrite={false} />
          </line>
        );
      })}
    </group>
  );
});
```

- [ ] **Step 2: Commit**

```bash
git add src/components/hub/NeuralField/ElectricArc.tsx
git commit -m "feat(neuralfield): electric arc bolts with ring-buffer cap"
```

---

### Task 11: `NeuralField` orchestrator — assemble the scene

**Files:**
- Modify: `src/components/hub/NeuralField/NeuralField.tsx` (replace the Task-6 placeholder)

**Interfaces:**
- Consumes: everything from Tasks 3–10, store slices (`agents`, `veraState`, `activityLevel`), and the SSE `log_line`/`agent_activity` already in the store.

- [ ] **Step 1: Assemble the R3F scene with bloom**

`src/components/hub/NeuralField/NeuralField.tsx`:
```tsx
import { useMemo, useRef, useEffect } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { EffectComposer, Bloom } from '@react-three/postprocessing';
import * as THREE from 'three';
import { useMercurial } from '../../../state/store';
import { layout } from './clusterLayout';
import { useUsageWeights } from './useUsageWeights';
import { HeatField } from './mindsEyeFocus';
import { NodeField } from './NodeField';
import { TraceLines } from './TraceLines';
import { IrisCore } from './IrisCore';
import { ArcLayer, type ArcHandle } from './ElectricArc';

function Scene() {
  const agents = useMercurial((s) => s.agents);
  const tasks = useMercurial((s) => s.tasks);           // ring buffer of TaskEvents (log_line)
  const nodes = useMemo(() => layout(agents.map(a => ({ id: a.id, project: a.project, hasAutomation: a.hasAutomation }))), [agents]);
  const weights = useUsageWeights();

  const heat = useRef(new HeatField());
  const focusRef = useRef(new THREE.Vector3());
  const intensityRef = useRef(0);
  const arc = useRef<ArcHandle>(null);
  const lastTaskTs = useRef<string | null>(null);
  const nodeById = useMemo(() => new Map(nodes.map(n => [n.id, n])), [nodes]);

  // New log_line events → deposit heat + spawn a bolt from Vera to that node.
  useEffect(() => {
    const latest = tasks[tasks.length - 1];
    if (!latest || latest.ts === lastTaskTs.current) return;
    lastTaskTs.current = latest.ts;
    heat.current.deposit(latest.agentId, 1);
    const n = nodeById.get(latest.agentId);
    if (n && arc.current) {
      const color = latest.kind === 'alert' ? '#ffb020' : latest.kind === 'trigger' ? '#5b8cff' : '#00e5c0';
      arc.current.spawn([0,0,0], n.pos, color);
    }
  }, [tasks, nodeById]);

  useFrame((_s, dt) => {
    heat.current.decay(dt);
    const { center, intensity } = heat.current.focus(nodes.map(n => ({ id: n.id, pos: n.pos })));
    focusRef.current.lerp(new THREE.Vector3(...center), 0.1);
    intensityRef.current = intensity;
  });

  return (
    <>
      <TraceLines nodes={nodes} weights={weights} />
      <NodeField nodes={nodes} weights={weights} />
      <IrisCore focusRef={focusRef} intensityRef={intensityRef} />
      <ArcLayer ref={arc} />
    </>
  );
}

export default function NeuralField() {
  return (
    <div className="relative h-[420px] w-full">
      <Canvas camera={{ position: [0, 0, 14], fov: 50 }} gl={{ antialias: true, alpha: true }}>
        <Scene />
        <EffectComposer>
          <Bloom intensity={1.4} luminanceThreshold={0.1} luminanceSmoothing={0.9} mipmapBlur />
        </EffectComposer>
      </Canvas>
    </div>
  );
}
```
> Note: `activityLevel` can additionally scale global heat deposit if desired; baseline uses discrete `log_line` events, which is the honest per-agent signal.

- [ ] **Step 2: Build**

```bash
npm run build
```
Expected: passes with no TS/three errors.

- [ ] **Step 3: Visual smoke**

```bash
npm run dev   # plus the bridge, per memory/reference_dashboard_ops.md
```
In the browser (over the SSH tunnel): confirm
  1. clusters render as a glowing pointillist field with bloom;
  2. heavily-used agents have visibly brighter/thicker traces;
  3. a real (or simulated) `log_line` fires an electric bolt from center to that node;
  4. the iris rotates toward active regions and the pupil dilates on bursts;
  5. the corner toggle swaps to the orb and back; orb mode does not load the three.js chunk (devtools Network).

- [ ] **Step 4: Commit**

```bash
git add src/components/hub/NeuralField/NeuralField.tsx
git commit -m "feat(neuralfield): assemble 3D scene — nodes, traces, iris, arcs, bloom"
```

---

### Task 12: Rebuild, deploy note, and docs

**Files:**
- Modify: `workspace/mercurial_dashboard/PATTERNS.md` (document the neural-field pattern + hubMode)
- Modify: memory (`reference_dashboard_ops.md` if the rebuild step changes)

- [ ] **Step 1: Production build + serve check**

```bash
npm run build && npm run preview
```
Expected: the built bundle serves; 3D field renders in the production build (bloom shaders survive minification).

- [ ] **Step 2: Document the pattern**

Add a short section to `PATTERNS.md`: the neural field is data-driven (manifest + `/api/usage` + SSE), pure logic is tested under `node --test`, visuals are R3F under a lazy Canvas, and `hubMode` (localStorage) toggles the orb fallback.

- [ ] **Step 3: Note the rebuild step** in `memory/reference_dashboard_ops.md` if the frontend rebuild/deploy differs now that three.js is a dependency (larger 3d chunk).

- [ ] **Step 4: Commit**

```bash
git add workspace/mercurial_dashboard/PATTERNS.md
git commit -m "docs(dashboard): document neural-field pattern + hubMode fallback"
```

---

## Self-Review

**Spec coverage:**
- Groupings + automations as nodes → Task 3 (`clusterLayout`). ✓
- Circuit weight = decayed usage (myelination) → Task 2 (`/api/usage`), Task 4 (`weights`), Task 8 (`TraceLines`). ✓
- Active-session electric arcs → Task 10 (`ElectricArc`), Task 11 (wire to `log_line`). ✓
- Literal iris + convolutional mind's-eye focus → Task 5 (`mindsEyeFocus`), Task 9 (`IrisCore`), Task 11 (drive it). ✓
- GPU/3D via R3F + bloom → Tasks 1, 7–11. ✓
- Keep orb fallback + lazy load → Task 6 (`hubMode`, `HubSwitch`, lazy). ✓
- Pointillism → Task 7 (instanced points shader). ✓
- 30-day / 7-day windows → Task 2 (`countUsage` window 30), Task 4 (`TAU_MS` 7d). ✓
- Testing via `node --test` → Tasks 2–5 each ship a test. ✓

**Placeholder scan:** No "TBD"s. Visual Tasks 7–10 carry complete baseline component code with explicit "extension note" tuning callouts (aesthetic polish is inherently iterative post-render, not a missing requirement). Task 3 Step 2 flags the `.ts`-under-`node --test` import question with a concrete fallback (compile or `.mjs`).

**Type consistency:** `LaidOutNode` (id/kind/project/pos/parentId) is produced by Task 3 and consumed identically in Tasks 7, 8, 11. `UsageRow` (agentId/count/lastTs) matches between Task 2's endpoint output and Task 4's `computeWeights`. `HeatField.deposit/decay/focus` signatures match between Task 5 and Task 11. `ArcHandle.spawn(from,to,color)` matches between Task 10 and Task 11. `hubMode: '3d'|'orb'` matches across Tasks 6 and the toggle.
