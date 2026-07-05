# Mercurial — Streaming State Architecture

How the dashboard stays fluid at 60fps while reacting to live agentic backend
processes.

## Data flow

```
OS state files                agentic-bridge (127.0.0.1:8787)        browser
────────────────              ─────────────────────────────          ─────────────────────────
system/vera/state.json ──fs.watch──┐
system/logs/vera.log   ──fs.watch──┼─ debounce 250ms ─ SSE /events ─→ useAgenticStream()
network_coordinator/state.json ─30s┘                                      │ throttle 250ms
system/manifest.json  ── GET /api/manifest  (snapshot on mount)           ▼
projects/*/PROJECT.yaml ─ GET /api/projects (snapshot on mount)      Zustand store (slices)
                                                                          │ selector subscriptions
                                                                          ▼
                                                              components (memo, slice-scoped)
                                                                          │
                                                          motion values + springs (no re-render)
```

## The three layers

### 1. Transport — SSE, debounced at the source
- One `EventSource` for the whole app (`useAgenticStream`), auto-reconnecting.
- The bridge debounces `fs.watch` bursts (a Vera pass touches state.json
  multiple times) to 250ms, so the browser never sees write storms.
- Event types: `vera_state`, `agent_activity`, `log_line`, `system_load`,
  `prompt_token` (WP8).

### 2. Store — Zustand slices with selector subscriptions
- Single store, six slices: `vera`, `agents`, `tasks`, `projects`, `system`, `ui`.
- Every component subscribes via a **selector** (`useMercurial((s) => s.veraState)`),
  so a log line arriving re-renders only `TaskRibbons` — never the hub, canvas,
  or sidebar.
- `tasks` is a **ring buffer capped at 500** (`LOG_RING_MAX`): an overnight
  session cannot grow memory, and `TaskRibbons` renders only the last 24.
- High-frequency numeric state (`activityLevel`) is throttled again client-side
  (250ms trailing-edge) before touching the store.

### 3. Motion — springs run outside React
The critical pattern (see `NeuralHub.tsx`):

```tsx
const activity = useMotionValue(0);          // written from store effect
const smoothed = useSpring(activity, springs.molten);
const scale = useTransform(smoothed, [0, 1], [1, 1.06]);
```

Store updates only *set a motion value*; Framer Motion's spring integrates it
on the animation frame loop and writes transforms directly to the DOM. A burst
of ten SSE events produces **zero additional React renders** — the hub just
breathes toward the new target. The same pattern drives `ReactiveField`
opacity. The `LiquidCore` canvas reads `activityRef.current` inside its own
rAF loop, fully decoupled from React.

## Render-cost rules

| Rule | Where enforced |
|---|---|
| Animate transform/opacity only | all components; no width/height/top animation |
| Canvas rAF pauses on hidden tab | `LiquidCore` visibilitychange handler |
| ≤2 nested `backdrop-filter` layers | `.glass` / `.glass-deep` usage convention |
| `React.memo` on every leaf panel | all components in `src/components/` |
| React Flow virtualization | `onlyRenderVisibleElements` on `AutomationCanvas` |
| Log history bounded | `LOG_RING_MAX = 500` in `store.ts` |

## Why SSE and not WebSockets
The flow is one-directional (OS → UI); prompting and staging are ordinary POST
requests. SSE gives auto-reconnect, HTTP semantics through the Vite proxy, and
no heartbeat plumbing. Prompt responses stream back on the same SSE channel as
`prompt_token` events keyed by request id (WP8 contract).
