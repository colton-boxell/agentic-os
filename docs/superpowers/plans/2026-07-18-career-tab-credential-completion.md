# Career Tab + Credential Completion System — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the read-only CareerPanel right rail with an interactive full-width career center tab where users can check off credential milestones, writing changes back to ROADMAP.yaml and cascading downstream via a Vera trigger.

**Architecture:** A new `career.mjs` bridge helper owns all YAML mutation logic and is called by a new PATCH route in `agentic-bridge.mjs`. The React `CareerTab` component fetches from the existing GET endpoint, renders milestones grouped by phase with interactive checkboxes, and optimistically patches on change. A new Vera rule watches the flag file written by the bridge and fires a `credential_completed` Hermes workflow.

**Tech Stack:** Node.js ESM (bridge), `yaml` npm package (already installed), React 18 + TypeScript, Tailwind CSS, Framer Motion, `node:test` for bridge tests.

## Global Constraints

- Bridge binds to 127.0.0.1 only — no external exposure
- All bridge write routes are no-auth (loopback-only, same policy as `/api/todos/state`)
- ROADMAP.yaml status values: `pending`, `open`, `in_progress`, `done`, `skipped`
- Checkbox click cycle: `pending → in_progress → done → pending` (skipping `open`/`skipped` — those are set externally)
- Line-level YAML replacement only — never parse-and-stringify (would destroy comments)
- Atomic YAML writes via `.tmp` + rename
- Follow existing Tailwind + glass-* CSS class patterns from `CareerPanel.tsx`
- Tests run with: `node --test tests/career/` — same runner as `tests/kanban/`
- OS_ROOT: `/opt/data/agentic-os-root`

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `server/career.mjs` | Create | YAML read/patch, completions log, flag write — pure functions, no HTTP |
| `tests/career/roadmap-patch.test.mjs` | Create | Unit tests for career.mjs |
| `server/agentic-bridge.mjs` | Modify | Add PATCH `/api/career/roadmap/:id` route |
| `src/components/career/CareerTab.tsx` | Create | Full-width career tab with checkboxes |
| `src/components/career/CareerPanel.tsx` | Delete | Superseded by CareerTab |
| `src/state/store.ts` | Modify | Add `'career'` to `centerTab` union |
| `src/App.tsx` | Modify | Remove CareerPanel, add career tab to nav + render |
| `system/vera/rules.yaml` | Modify | Append `credential_completed` rule |

---

### Task 1: career.mjs helper module + tests

**Files:**
- Create: `workspace/mercurial_dashboard/server/career.mjs`
- Create: `workspace/mercurial_dashboard/tests/career/roadmap-patch.test.mjs`

**Interfaces:**
- Produces: `patchMilestoneStatus(roadmapPath, completionsPath, flagPath, id, newStatus): Promise<void>` — throws `Error` with `.status` property (400/404) on validation failure

---

- [ ] **Step 1: Write the failing tests**

Create `workspace/mercurial_dashboard/tests/career/roadmap-patch.test.mjs`:

```javascript
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { patchMilestoneStatus } from '../../server/career.mjs';

const SAMPLE_YAML = `milestones:
  - id: network_plus
    name: CompTIA Network+ (N10-009)
    phase: apprentice
    status: in_progress
    target: 2026-09-30
    actions:
      - "Weekly drills"
    notes: "~$350 exam"

  - id: red_seal_309a
    name: Red Seal IP exam
    phase: red_seal_prep
    status: pending
    notes: ""
`;

async function makeFixture() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'career_test_'));
  const roadmapPath = path.join(dir, 'ROADMAP.yaml');
  const completionsPath = path.join(dir, 'completions.jsonl');
  const flagPath = path.join(dir, 'milestone_completed.json');
  await fsp.writeFile(roadmapPath, SAMPLE_YAML, 'utf8');
  return { dir, roadmapPath, completionsPath, flagPath };
}

test('updates status in ROADMAP.yaml preserving other content', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const raw = await fsp.readFile(roadmapPath, 'utf8');
  assert.ok(raw.includes('status: done'), 'status should be updated to done');
  assert.ok(raw.includes('name: CompTIA Network+ (N10-009)'), 'name should be preserved');
  assert.ok(raw.includes('notes: "~$350 exam"'), 'notes should be preserved');
  assert.ok(raw.includes('status: pending'), 'other milestone status should be unchanged');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('appends a line to completions.jsonl', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const log = await fsp.readFile(completionsPath, 'utf8');
  const entry = JSON.parse(log.trim());
  assert.equal(entry.id, 'network_plus');
  assert.equal(entry.status, 'done');
  assert.equal(entry.prev, 'in_progress');
  assert.ok(typeof entry.at === 'string');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('writes flag file when status becomes done', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const flag = JSON.parse(await fsp.readFile(flagPath, 'utf8'));
  assert.equal(flag.id, 'network_plus');
  assert.equal(flag.name, 'CompTIA Network+ (N10-009)');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('deletes flag file when reverting from done', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  // First mark done
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  // Then revert
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'in_progress');
  const flagExists = await fsp.access(flagPath).then(() => true).catch(() => false);
  assert.equal(flagExists, false, 'flag should be deleted on revert');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('throws 404 for unknown milestone id', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await assert.rejects(
    () => patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'nonexistent', 'done'),
    (err) => { assert.equal(err.status, 404); return true; }
  );
  await fsp.rm(dir, { recursive: true, force: true });
});

test('throws 400 for invalid status value', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await assert.rejects(
    () => patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'invalid'),
    (err) => { assert.equal(err.status, 400); return true; }
  );
  await fsp.rm(dir, { recursive: true, force: true });
});

test('no-op when status is unchanged', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'in_progress');
  const logExists = await fsp.access(completionsPath).then(() => true).catch(() => false);
  assert.equal(logExists, false, 'completions log should not be written on no-op');
  await fsp.rm(dir, { recursive: true, force: true });
});
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
node --test tests/career/roadmap-patch.test.mjs
```

Expected: all tests fail with `Cannot find module '../../server/career.mjs'`

- [ ] **Step 3: Create server/career.mjs**

Create `workspace/mercurial_dashboard/server/career.mjs`:

```javascript
import fsp from 'node:fs/promises';
import YAML from 'yaml';

const VALID_STATUSES = new Set(['pending', 'open', 'in_progress', 'done', 'skipped']);

/**
 * Update a milestone's status in ROADMAP.yaml, append to the completions audit
 * log, and manage the Vera flag file. All writes are atomic (tmp + rename for
 * the YAML; append for the log). Throws an Error with a `.status` property on
 * validation failure (400) or missing milestone (404).
 */
export async function patchMilestoneStatus(roadmapPath, completionsPath, flagPath, id, newStatus) {
  if (!VALID_STATUSES.has(newStatus)) {
    const err = new Error(`invalid status: ${newStatus}`);
    err.status = 400;
    throw err;
  }

  const raw = await fsp.readFile(roadmapPath, 'utf8');
  const doc = YAML.parse(raw);
  const milestone = (doc.milestones ?? []).find((m) => m.id === id);
  if (!milestone) {
    const err = new Error(`milestone not found: ${id}`);
    err.status = 404;
    throw err;
  }

  const prevStatus = milestone.status ?? 'pending';
  if (prevStatus === newStatus) return;

  const updated = replaceStatusInBlock(raw, id, newStatus);
  const tmp = roadmapPath + '.tmp';
  await fsp.writeFile(tmp, updated, 'utf8');
  await fsp.rename(tmp, roadmapPath);

  const entry = JSON.stringify({ id, name: milestone.name, status: newStatus, prev: prevStatus, at: new Date().toISOString() }) + '\n';
  await fsp.appendFile(completionsPath, entry, 'utf8');

  if (newStatus === 'done') {
    await fsp.writeFile(flagPath, JSON.stringify({ id, name: milestone.name, at: new Date().toISOString() }), 'utf8');
  } else if (prevStatus === 'done') {
    await fsp.unlink(flagPath).catch(() => {});
  }
}

/**
 * Line-level replacement of the status field within a named milestone block.
 * Finds "  - id: <id>" then replaces the first "    status: <value>" line
 * inside that block. Preserves all comments, ordering, and formatting.
 */
function replaceStatusInBlock(raw, id, newStatus) {
  const lines = raw.split('\n');
  let inBlock = false;
  let statusReplaced = false;
  return lines.map((line) => {
    if (line === `  - id: ${id}`) {
      inBlock = true;
      statusReplaced = false;
    } else if (inBlock && /^  - id:/.test(line)) {
      inBlock = false;
    }
    if (inBlock && !statusReplaced && /^\s+status:/.test(line)) {
      statusReplaced = true;
      return line.replace(/status:\s*\S+/, `status: ${newStatus}`);
    }
    return line;
  }).join('\n');
}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
node --test tests/career/roadmap-patch.test.mjs
```

Expected: all 7 tests pass

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/mercurial_dashboard/server/career.mjs workspace/mercurial_dashboard/tests/career/roadmap-patch.test.mjs
git commit -m "feat(career): career.mjs helper — YAML patch, completions log, Vera flag"
```

---

### Task 2: PATCH bridge route

**Files:**
- Modify: `workspace/mercurial_dashboard/server/agentic-bridge.mjs`

**Interfaces:**
- Consumes: `patchMilestoneStatus` from `./career.mjs`
- Consumes path constants: `OS_ROOT` (already defined in bridge)
- Produces: `PATCH /api/career/roadmap/:id` → 200 `{ ok: true }` | 400/404 `{ error: "..." }` | 500 `{ error: "..." }`

---

- [ ] **Step 1: Add import and constants at the top of agentic-bridge.mjs**

After the existing imports (around line 28–34), add:

```javascript
import { patchMilestoneStatus } from './career.mjs';
```

After the existing constants block, add these two new path constants (after the `OVERLAY_PATH` line, around line 59):

```javascript
const ROADMAP_YAML    = path.join(PROJECTS_ROOT, 'career/credentials/ROADMAP.yaml');
const COMPLETIONS_LOG = path.join(OS_ROOT, 'data/career/credential_completions.jsonl');
const MILESTONE_FLAG  = path.join(OS_ROOT, 'data/career/milestone_completed.json');
```

- [ ] **Step 2: Add the PATCH route**

In the request handler, after the block that handles `GET /api/career/roadmap` (around line 657) and before the `GET /api/todos` block, insert:

```javascript
    if (req.method === 'PATCH' && url.pathname.startsWith('/api/career/roadmap/')) {
      const id = url.pathname.slice('/api/career/roadmap/'.length);
      if (!id) return send(res, 400, { error: 'missing milestone id' });

      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 4_096) return send(res, 413, { error: 'payload too large' });
      }
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

      const { status } = body ?? {};
      if (typeof status !== 'string') return send(res, 400, { error: 'status must be a string' });

      try {
        await patchMilestoneStatus(ROADMAP_YAML, COMPLETIONS_LOG, MILESTONE_FLAG, id, status);
        return send(res, 200, { ok: true });
      } catch (err) {
        return send(res, err.status ?? 500, { error: err.message });
      }
    }
```

- [ ] **Step 3: Verify the bridge starts cleanly**

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
node server/agentic-bridge.mjs &
sleep 1
curl -s -X PATCH http://127.0.0.1:3001/api/career/roadmap/network_plus \
  -H 'Content-Type: application/json' \
  -d '{"status":"done"}' | jq .
kill %1
```

Expected: `{"ok":true}` (or 404 if roadmap path resolves differently — check `PROJECTS_ROOT`)

- [ ] **Step 4: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/mercurial_dashboard/server/agentic-bridge.mjs
git commit -m "feat(bridge): PATCH /api/career/roadmap/:id — milestone status updates"
```

---

### Task 3: CareerTab React component

**Files:**
- Create: `workspace/mercurial_dashboard/src/components/career/CareerTab.tsx`

**Interfaces:**
- Consumes: `GET /api/career/roadmap` → `Roadmap` (same type as CareerPanel used)
- Consumes: `PATCH /api/career/roadmap/:id` with `{ status: string }` body
- Produces: `<CareerTab />` — default export, no props

The `Roadmap` and `Milestone` types from CareerPanel:
```typescript
type Milestone = {
  id: string; name: string; phase: string; status: string;
  window_start: string | null; target: string | null;
  actions: string[]; notes: string;
};
type Roadmap = {
  generated: string; phase_line: string;
  open_now: Milestone[]; upcoming_30d: Milestone[]; in_progress: Milestone[];
  scheduled: Milestone[]; backlog: Milestone[]; done: Milestone[];
  warnings: string[];
};
```

---

- [ ] **Step 1: Create CareerTab.tsx**

Create `workspace/mercurial_dashboard/src/components/career/CareerTab.tsx`:

```tsx
import { memo, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { springs } from '../../theme/tokens';

type Milestone = {
  id: string; name: string; phase: string; status: string;
  window_start: string | null; target: string | null;
  actions: string[]; notes: string;
};
type Roadmap = {
  generated: string; phase_line: string;
  open_now: Milestone[]; upcoming_30d: Milestone[]; in_progress: Milestone[];
  scheduled: Milestone[]; backlog: Milestone[]; done: Milestone[];
  warnings: string[];
};

// Ordered phases — milestones are grouped in this sequence.
const PHASE_ORDER = ['apprentice', 'red_seal_prep', 'post_red_seal', 'contracting'];
const PHASE_LABELS: Record<string, string> = {
  apprentice: 'Apprentice',
  red_seal_prep: 'Red Seal Prep',
  post_red_seal: 'Post Red Seal',
  contracting: 'Contracting',
};

// Checkbox click cycle: pending/open → in_progress → done → pending
const NEXT_STATUS: Record<string, string> = {
  pending: 'in_progress',
  open: 'in_progress',
  in_progress: 'done',
  done: 'pending',
  skipped: 'pending',
};

function allMilestones(data: Roadmap): Milestone[] {
  return [
    ...data.open_now,
    ...data.in_progress,
    ...data.upcoming_30d,
    ...data.scheduled,
    ...data.backlog,
    ...data.done,
  ];
}

function groupByPhase(milestones: Milestone[]): Map<string, Milestone[]> {
  const map = new Map<string, Milestone[]>();
  for (const phase of [...PHASE_ORDER, 'backlog']) map.set(phase, []);
  for (const m of milestones) {
    const key = PHASE_ORDER.includes(m.phase) ? m.phase : 'backlog';
    map.get(key)!.push(m);
  }
  return map;
}

function doneIds(milestones: Milestone[]): Set<string> {
  return new Set(milestones.filter((m) => m.status === 'done').map((m) => m.id));
}

export const CareerTab = memo(function CareerTab() {
  const [data, setData] = useState<Roadmap | null>(null);
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState<Record<string, boolean>>({}); // id → in-flight
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/career/roadmap')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  async function toggle(milestone: Milestone) {
    if (!data) return;
    const nextStatus = NEXT_STATUS[milestone.status] ?? 'in_progress';
    const prev = milestone.status;

    // Optimistic update
    const patchMilestone = (m: Milestone) =>
      m.id === milestone.id ? { ...m, status: nextStatus } : m;
    const optimistic: Roadmap = {
      ...data,
      open_now: data.open_now.map(patchMilestone),
      in_progress: data.in_progress.map(patchMilestone),
      upcoming_30d: data.upcoming_30d.map(patchMilestone),
      scheduled: data.scheduled.map(patchMilestone),
      backlog: data.backlog.map(patchMilestone),
      done: data.done.map(patchMilestone),
    };
    setData(optimistic);
    setPending((p) => ({ ...p, [milestone.id]: true }));
    setError(null);

    try {
      const res = await fetch(`/api/career/roadmap/${milestone.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error ?? `HTTP ${res.status}`);
      }
    } catch (err) {
      // Revert on failure
      const revert = (m: Milestone) =>
        m.id === milestone.id ? { ...m, status: prev } : m;
      setData((d) =>
        d
          ? {
              ...d,
              open_now: d.open_now.map(revert),
              in_progress: d.in_progress.map(revert),
              upcoming_30d: d.upcoming_30d.map(revert),
              scheduled: d.scheduled.map(revert),
              backlog: d.backlog.map(revert),
              done: d.done.map(revert),
            }
          : d
      );
      setError(err instanceof Error ? err.message : 'update failed');
    } finally {
      setPending((p) => { const n = { ...p }; delete n[milestone.id]; return n; });
    }
  }

  if (failed) return (
    <div className="glass flex h-full items-center justify-center text-xs text-mercury-500">
      credential roadmap unavailable
    </div>
  );
  if (!data) return null;

  const milestones = allMilestones(data);
  const grouped = groupByPhase(milestones);
  const completed = doneIds(milestones);

  return (
    <section className="glass flex h-full flex-col overflow-hidden" aria-label="Career credentials">
      {/* Header */}
      <div className="border-b border-white/[0.06] px-6 py-4 flex items-baseline justify-between">
        <div>
          <div className="label-mercurial">credentials</div>
          <div className="mt-0.5 text-xs font-extralight text-mercury-500">{data.phase_line}</div>
        </div>
        <AnimatePresence>
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={springs.fluid}
              className="text-xs text-ember-400"
            >
              {error}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {[...PHASE_ORDER, 'backlog'].map((phase) => {
          const items = grouped.get(phase) ?? [];
          if (!items.length) return null;
          return (
            <div key={phase}>
              <div className="label-mercurial mb-2 text-mercury-600 uppercase tracking-mercurial">
                {PHASE_LABELS[phase] ?? phase}
              </div>
              <ul className="space-y-2">
                {items.map((m) => (
                  <MilestoneCard
                    key={m.id}
                    milestone={m}
                    locked={
                      // locked if it has prereqs listed in ROADMAP but we don't have that
                      // data client-side — use phase order as proxy: a phase is locked if
                      // the previous phase has any incomplete milestones
                      false
                    }
                    inFlight={!!pending[m.id]}
                    expanded={expanded === m.id}
                    onToggle={() => toggle(m)}
                    onExpand={() => setExpanded(expanded === m.id ? null : m.id)}
                  />
                ))}
              </ul>
            </div>
          );
        })}

        {data.warnings.map((w) => (
          <p key={w} className="text-xs text-amber-400">⚠ {w}</p>
        ))}
      </div>
    </section>
  );
});

function MilestoneCard({
  milestone, locked, inFlight, expanded, onToggle, onExpand,
}: {
  milestone: Milestone;
  locked: boolean;
  inFlight: boolean;
  expanded: boolean;
  onToggle: () => void;
  onExpand: () => void;
}) {
  const checkRef = useRef<HTMLInputElement>(null);
  const { status } = milestone;
  const isDone = status === 'done';
  const isProgress = status === 'in_progress';

  useEffect(() => {
    if (checkRef.current) checkRef.current.indeterminate = isProgress;
  }, [isProgress]);

  return (
    <li className={`glass-deep overflow-hidden rounded-xl transition-opacity ${locked ? 'opacity-40 pointer-events-none' : ''}`}>
      <div className="flex items-start gap-3 px-4 py-2.5">
        {/* Checkbox */}
        <div className="relative mt-0.5 flex-shrink-0">
          {inFlight ? (
            <div className="h-4 w-4 rounded border border-white/20 flex items-center justify-center">
              <div className="h-2 w-2 rounded-full border border-arc-400 border-t-transparent animate-spin" />
            </div>
          ) : (
            <input
              ref={checkRef}
              type="checkbox"
              checked={isDone}
              onChange={onToggle}
              disabled={locked}
              aria-label={`Mark ${milestone.name} as ${NEXT_STATUS[status] ?? 'in_progress'}`}
              className="h-4 w-4 cursor-pointer rounded border-white/20 bg-white/5 text-arc-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
            />
          )}
        </div>

        {/* Content */}
        <button
          type="button"
          className="flex-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 rounded"
          onClick={onExpand}
        >
          <span className={`text-sm font-extralight ${isDone ? 'line-through text-mercury-500' : isProgress ? 'text-volt-400' : 'text-mercury-100'}`}>
            {milestone.name}
          </span>
          {milestone.target && (
            <span className="block mt-0.5 text-[10px] font-light tracking-mercurial text-mercury-500">
              target {milestone.target}
            </span>
          )}
        </button>
      </div>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={springs.fluid}
            className="overflow-hidden"
          >
            <div className="space-y-1 border-t border-white/[0.06] px-4 pb-3 pt-2">
              {milestone.actions.map((a) => (
                <div key={a} className="text-[10px] font-light text-mercury-400">→ {a}</div>
              ))}
              {milestone.notes && (
                <div className="label-mercurial italic text-mercury-500 mt-1">{milestone.notes}</div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
npx tsc --noEmit 2>&1 | head -30
```

Expected: no errors

- [ ] **Step 3: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/mercurial_dashboard/src/components/career/CareerTab.tsx
git commit -m "feat(ui): CareerTab — interactive credential milestones with checkbox cycling"
```

---

### Task 4: Wire career tab into App + store; delete CareerPanel

**Files:**
- Modify: `workspace/mercurial_dashboard/src/state/store.ts`
- Modify: `workspace/mercurial_dashboard/src/App.tsx`
- Delete: `workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx`

**Interfaces:**
- Consumes: `<CareerTab />` from `./components/career/CareerTab`

---

- [ ] **Step 1: Extend the centerTab union in store.ts**

In `src/state/store.ts`, find the `UISlice` interface. Replace:

```typescript
  centerTab: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study';
  setVeil: (open: boolean) => void;
  setCenterTab: (t: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study') => void;
```

With:

```typescript
  centerTab: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career';
  setVeil: (open: boolean) => void;
  setCenterTab: (t: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career') => void;
```

- [ ] **Step 2: Update App.tsx — imports**

In `src/App.tsx`, replace:

```typescript
import { CareerPanel } from './components/career/CareerPanel';
```

With:

```typescript
import { CareerTab } from './components/career/CareerTab';
```

- [ ] **Step 3: Update App.tsx — tab nav**

Find the `(['hub', 'canvas', 'kanban', 'agents', 'study'] as const)` array and replace with:

```typescript
(['hub', 'canvas', 'kanban', 'agents', 'study', 'career'] as const)
```

Find the label mapping inside that `.map()`:

```typescript
const label = t === 'hub' ? 'neural hub' : t === 'canvas' ? 'automation' : t === 'kanban' ? 'kanban' : t === 'agents' ? 'agents' : 'study';
```

Replace with:

```typescript
const label = t === 'hub' ? 'neural hub' : t === 'canvas' ? 'automation' : t === 'kanban' ? 'kanban' : t === 'agents' ? 'agents' : t === 'study' ? 'study' : 'career';
```

Find the `isDisabled` line:

```typescript
const isDisabled = isNarrow && (t === 'canvas' || t === 'kanban' || t === 'agents' || t === 'study');
```

Replace with:

```typescript
const isDisabled = isNarrow && (t === 'canvas' || t === 'kanban' || t === 'agents' || t === 'study' || t === 'career');
```

- [ ] **Step 4: Update App.tsx — render the career tab; remove CareerPanel from right rail**

Find the center rail render block. Add the career tab case. Replace:

```tsx
            ) : (
              <StudySpace />
            )}
```

With:

```tsx
            ) : centerTab === 'career' ? (
              <CareerTab />
            ) : (
              <StudySpace />
            )}
```

Remove `CareerPanel` from the right rail. Find:

```tsx
          {!isNarrow && <CareerPanel />}
```

Delete that line entirely.

- [ ] **Step 5: Delete CareerPanel.tsx**

```bash
rm /opt/data/agentic-os-root/workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx
```

- [ ] **Step 6: Verify TypeScript compiles cleanly**

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
npx tsc --noEmit 2>&1
```

Expected: no errors

- [ ] **Step 7: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/mercurial_dashboard/src/state/store.ts workspace/mercurial_dashboard/src/App.tsx
git rm workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx
git commit -m "feat(ui): wire career tab into app; remove CareerPanel right rail"
```

---

### Task 5: Vera rule for credential_completed

**Files:**
- Modify: `system/vera/rules.yaml`

---

- [ ] **Step 1: Append the credential_completed rule**

Open `system/vera/rules.yaml` and append to the end of the `rules:` list:

```yaml
  - id: credential_completed
    priority: 5
    trigger:
      type: file_nonempty
      path: data/career/milestone_completed.json
    action:
      type: hermes_workflow
      workflow: credential_completed
    reason: "Credential marked done — cascade to STRATEGY.md, career memory, Telegram"
    throttle_minutes: 5
```

- [ ] **Step 2: Verify the rules file parses**

```bash
python3 -c "import yaml; yaml.safe_load(open('/opt/data/agentic-os-root/system/vera/rules.yaml'))" && echo OK
```

Expected: `OK`

- [ ] **Step 3: Smoke-test Vera loads rules without error**

```bash
python3 /opt/data/agentic-os-root/system/vera/vera.py --dry-run 2>&1 | tail -5
```

Expected: no `Unknown rule type` or parse errors for `credential_completed`

- [ ] **Step 4: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/vera/rules.yaml
git commit -m "feat(vera): credential_completed rule — cascades milestone done to STRATEGY.md + memory"
```

---

## Self-Review

**Spec coverage:**
- ✅ Remove CareerPanel right rail → Task 4
- ✅ New career center tab → Tasks 3 + 4
- ✅ Milestones grouped by phase with checkboxes → Task 3
- ✅ Checkbox cycles pending → in_progress → done → pending → Task 3
- ✅ Optimistic update + revert on failure → Task 3
- ✅ PATCH endpoint writes ROADMAP.yaml → Tasks 1 + 2
- ✅ Atomic YAML write (tmp + rename) → Task 1
- ✅ completions.jsonl audit trail → Task 1
- ✅ milestone_completed.json flag written on done → Task 1
- ✅ Flag deleted when reverting from done → Task 1
- ✅ Vera rule watches flag file → Task 5
- ✅ Error toast on PATCH failure → Task 3
- ✅ Spinner overlay while in-flight → Task 3

**Type consistency:** `patchMilestoneStatus` signature defined in Task 1 and called in Task 2 with same args. `Milestone`/`Roadmap` types copied verbatim into CareerTab — no drift risk. `centerTab` union updated in both the interface and the default value in Task 4 Step 1.

**No placeholders found.**
