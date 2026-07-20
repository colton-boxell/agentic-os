# Mercurial Dashboard — Patterns Reference

> Read this before touching any file in this project. It captures every
> convention an implementer needs to match the existing codebase without
> exploring a dozen files first.

---

## Repo layout

```
workspace/mercurial_dashboard/
├── server/
│   ├── agentic-bridge.mjs   # HTTP + SSE bridge (port 8787, loopback-only)
│   ├── career.mjs           # pure helpers: career data mutations
│   └── kanban.mjs           # pure helpers: kanban board state
├── src/
│   ├── App.tsx              # root; owns tab nav + three-rail layout
│   ├── state/store.ts       # zustand store — single source of truth for UI state
│   ├── theme/tokens.ts      # palette, springs, fades, SystemState — NEVER hardcode colours
│   ├── styles/global.css    # glass utility classes (see below)
│   ├── components/<domain>/ # one folder per domain (career/, hub/, study/, …)
│   └── hooks/               # shared hooks: useWindowSize, useAgentPrompt
├── tests/                   # node:test unit tests for server helpers
└── dist/                    # built frontend — served by frontend-server.mjs
```

After any change to `src/`: run `npm run build` in this directory before
the change is visible. The frontend server serves from `dist/` only.

---

## Glass utility classes

Defined in `src/styles/global.css`. Use these; never write raw backdrop-blur
or box-shadow inline.

| Class | Use |
|---|---|
| `.glass` | Default panel — subtle white tint, rounded-2xl |
| `.glass-deep` | Heavier panel — `abyss-900/60` bg, stronger blur. Cards, drawers, overlays |

Both carry `shadow-glass-inset` and `border border-white/[0.08 or 0.06]`.

---

## Theme tokens (`src/theme/tokens.ts`)

Always import from here. Never hardcode hex values or spring configs.

```ts
import { springs, palette, fades, stateColor, stateGlow } from '../../theme/tokens';
// adjust relative path: components/<domain>/ → ../../theme/tokens
//                       components/         → ../theme/tokens (rare)
//                       App.tsx             → ./theme/tokens
```

**`palette`** — named colour stops:
- `palette.abyss.{950,900,800,700}` — background darks
- `palette.arc.{400,500,600}` — blue accent (idle state)
- `palette.volt.{400,500}` — yellow accent (sensing state)
- `palette.ember.{400,500,600}` — orange accent (acting / error state)
- `palette.mercury.{100,300,500}` — text scale (100=bright, 500=muted)

**`springs`** — Framer Motion spring presets:
- `springs.fluid` — default UI transitions (stiffness 120, damping 18)
- `springs.molten` — slow drift; hub breathing, ribbon reflow
- `springs.snap` — crisp snappy interactions; command veil, node snap

**`fades`** — non-spring durations: `fades.fast=0.15`, `fades.base=0.3`, `fades.slow=0.6`

**`SystemState`** / **`stateColor`** / **`stateGlow`** — `'idle'|'sensing'|'acting'|'error'`
mapped to arc/volt/ember hex and rgba glow strings.

---

## Zustand store (`src/state/store.ts`)

Import the hook:
```ts
import { useMercurial } from '../../state/store';
```

Read a slice:
```ts
const centerTab = useMercurial((s) => s.centerTab);
```

**Adding a new tab** requires two edits to `store.ts`:
1. Extend the `centerTab` union in the `UISlice` interface.
2. Extend the parameter type of `setCenterTab` to match.

```ts
// UISlice (before your change)
centerTab: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career';
setCenterTab: (t: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career') => void;
```

Both lines must be kept in sync — they are structurally redundant on purpose
(one is the state type, one is the setter's parameter type).

---

## Adding a center tab (App.tsx)

Three places to update:

```tsx
// 1. Tab list (drives the nav buttons):
(['hub', 'canvas', 'kanban', 'agents', 'study', 'career', 'YOUR_TAB'] as const).map(...)

// 2. Label map (inside the map body):
const label = ... t === 'YOUR_TAB' ? 'your label' : ...

// 3. Disabled on narrow screens (< 900 px):
const isDisabled = isNarrow && (... || t === 'YOUR_TAB');

// 4. Render branch (center rail conditional chain):
: centerTab === 'YOUR_TAB' ? (
  <YourTab />
) : (
  <StudySpace />   // ← StudySpace is always the final else; keep it there
)
```

Import the component at the top of App.tsx alongside the other tab imports.

---

## Bridge routes (`server/agentic-bridge.mjs`)

The bridge binds to `127.0.0.1:8787` only. All writes go through helper
modules; the bridge handler does only: parse → validate → delegate → send.

**GET endpoint pattern:**
```js
if (req.method === 'GET' && url.pathname === '/api/your/endpoint') {
  try {
    return send(res, 200, await getYourData());
  } catch {
    return send(res, 500, { error: 'unavailable' });
  }
}
```

**PATCH/POST with body pattern** (cap body at 4 096 bytes):
```js
if (req.method === 'PATCH' && url.pathname.startsWith('/api/your/resource/')) {
  const id = url.pathname.slice('/api/your/resource/'.length);
  if (!id) return send(res, 400, { error: 'missing id' });

  let raw = '';
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4_096) return send(res, 413, { error: 'payload too large' });
  }
  let body;
  try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

  try {
    await yourHelper(id, body.field);
    return send(res, 200, { ok: true });
  } catch (err) {
    return send(res, err.status ?? 500, { error: err.message });
  }
}
```

**Pure helpers live in separate `.mjs` modules** (e.g. `career.mjs`,
`kanban.mjs`). The bridge imports them; it does not contain business logic.

**Route registration in the file header comment** — update the endpoint list
at the top of `agentic-bridge.mjs` whenever you add a route.

---

## Component conventions

- **`memo(function ComponentName() {...})`** — wrap every exported component.
- **`useRef` for DOM imperative state** (e.g. indeterminate checkbox) rather
  than useEffect-driven attribute setting.
- **Optimistic updates**: update local state immediately; revert on API
  failure; show a spinner for in-flight requests.
- **Error toasts**: inline `error` state string rendered near the affected UI;
  auto-cleared after 4 s via `setTimeout`.
- Framer Motion: `<motion.div>` with `transition={springs.fluid}` for most
  transitions; `springs.snap` for command-level interactions.

---

## TypeScript

Run `npx tsc --noEmit` from `workspace/mercurial_dashboard/` to check types
before committing. The build will also catch errors but tsc is faster.

---

## DO NOT change (common implementer mistakes)

These have been accidentally modified in past sessions — treat them as off-limits
unless the task explicitly targets them:

| Thing | Why hands-off |
|---|---|
| `HERMES_BIN` default in `agentic-bridge.mjs` (`google/gemini-2.0-flash-exp:free`) | Free-tier model; changing it incurs cost |
| `const responded` guard in the Hermes POST handler | Prevents double-send on streaming responses |
| `console.log` lines that existed before your task | Leave pre-existing debug output alone |
| `SCAN_EXCLUDE` set in the bridge | Mirrors `sync_workspace.py`; changes break project scan |
| `springs`, `palette`, `fades` values in `tokens.ts` | Single source of truth; change only via a dedicated tokens task |

---

## Tests

Server helper tests live in `workspace/mercurial_dashboard/tests/` and use
Node's built-in `node:test` runner:

```bash
node --test tests/career/roadmap-patch.test.mjs
```

Write one test file per helper module under `tests/<domain>/`.

---

## Neural Field pattern (`src/components/hub/NeuralField/`)

The neural field is a data-driven 3D visualization of agent and project activity:

**Data sources:**
- Manifest (agent nodes from `agents` slice: `id`, `project`, `hasAutomation`)
- `/api/usage` endpoint: agent usage counts (`agentId`, `count`, `lastTs`) aggregated over 30-day window
- SSE events: live `log_line` and `agent_activity` streamed from the bridge

**Pure logic (tested via `node --import tsx --test tests/neuralfield/`):**
- `clusterLayout`: maps manifest agents → 2D grid of nodes (one cluster per project, automation subnodes)
- `useUsageWeights`: fetches `/api/usage` and returns per-agent weight (circuit strength / myelination)
- `mindsEyeFocus` / `HeatField`: convolutional heat field tracking activity over 7-day window; emits focus point and intensity

**Visuals (R3F + Three.js):**
- Lazy-loaded `<Canvas>` under a `<Suspense>` boundary (fallback: `NeuralHub` orb)
- `NodeField`: instanced points shader (pointillism layout)
- `TraceLines`: myelinated connections (weight → line opacity)
- `IrisCore`: literal iris + convolutional mind's-eye focus (tracked by `HeatField`)
- `ElectricArc`: electric arcs spawned on log_line events; color = event kind (trigger/alert/log)
- `EffectComposer`: Bloom post-process (survives minification in production build)

**Mode toggle (`hubMode` localStorage):**
- `HubSwitch` button (top-right) toggles between `'3d'` (NeuralField) and `'orb'` (NeuralHub fallback)
- Persisted in Zustand store; fallback on slow/missing network is the spinning orb (`NeuralHub`)
