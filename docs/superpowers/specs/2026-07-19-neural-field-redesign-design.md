# Neural Field Redesign — Design

**Date:** 2026-07-19
**Status:** Approved (design); implementation plan pending.
**Author:** Claude (brainstormed with Colton)
**Component replaced:** `workspace/mercurial_dashboard/src/components/hub/NeuralHub.tsx`

## Problem

The current central visual ("NeuralHub") is a single liquid-glass orb — one
breathing sphere with a rotating ring and a glow. It has no points and no
connections, so it reads as bland and, more importantly, shows almost nothing
about the actual system. The goal is a living map of the whole Agentic OS: Vera
at the center as a watchful mind's eye, the agents and their automations as a
pointillist constellation, and circuit traces whose weight encodes how heavily
each path is used — a map that visibly learns and grows.

## Principles

- **Every visual encodes real system state.** No purely decorative motion carries
  meaning it doesn't have. Ambient shimmer is explicitly subordinate to
  event-driven arcs.
- **Stay in the mercurial design system.** Reuse `theme/tokens` (`arc`/`volt`/
  `mercury`/`abyss`, `stateColor`, `stateGlow`, `springs`) and `LiquidCore`.
- **Motion runs outside React render.** Follow the existing pattern
  (`motionValue → spring → transform`); a burst of SSE events must not re-render
  the tree.

## Data sources

All three feeds already exist except one small new endpoint.

| Need | Source | New? |
|---|---|---|
| Node list + groupings | `/api/manifest` — 59 agents, each with `project` (cluster key), `status`, and an `automation` block (`script`, `schedule`, `log`) | existing |
| Active-session signal | SSE `log_line` (tagged `agentId` + `kind`: trigger/pass/job/alert) and `agent_activity` (`level`) | existing |
| Usage frequency (trace weight) | **new** `/api/usage` — per-agent/automation rolling-window log-activity counts | **NEW** |

### New endpoint: `GET /api/usage`

Server-side (`server/agentic-bridge.mjs`) counts activity per agent over a
rolling window and returns weights. Response shape:

```json
{
  "window_days": 30,
  "usage": [
    { "agentId": "career.jordan", "count": 42, "lastTs": "2026-07-19T10:30:00Z" }
  ]
}
```

- `count` = number of log entries in that agent's `automation.log` (and/or
  Vera-log `log_line`s tagged with the agentId) within `window_days`.
- Decay is applied client-side from `count` + `lastTs` (see Weight model).
- Endpoint is cheap: tail/count existing log files; cache for ~60s.

## Visual structure

```
               · trading ·
          o---------·---------o        o  = agent node (bright point)
        · |   automations    | ·       ·  = automation node / particle
    research   ((  VERA  ))   career    thick trace = heavily used (myelinated)
        · |                  | ·        thin trace  = rarely used (capillary)
          o---------·---------o
               · system ·
```

- **Center:** Vera as a literal **iris/eye** over `LiquidCore` (see Mind's-eye
  gaze).
- **Clusters:** one per manifest `project`, positioned radially around Vera.
  Each cluster is a loose pointillist swarm — nodes drift slightly so it reads
  organic, not gridded.
- **Agent node:** bright point. **Automation node:** smaller point tethered to
  its owning agent (the cron job beneath the persona). Agents with no
  `automation` block have no automation node.
- **Circuit trace:** Vera → cluster → agent → automation. Trace weight is the
  usage signal.

## Weight model — the "brain learning" mechanic (decay window)

Each trace's **stroke width, glow, and opacity** scale with a decayed usage
weight, log-scaled and spring-smoothed:

```
raw    = usage.count for the node (from /api/usage, window_days=30)
recency= exp(-Δt / τ)     where Δt = now - lastTs, τ ≈ 7 days
weight = log1p(raw) * recency      → normalized 0..1 across all nodes
```

- **Decay window (chosen over pure-cumulative):** "use it or lose it." A path
  that goes quiet slowly thins; a busy path thickens. Prevents every trace from
  maxing out over time and keeps the map honest about *current* behavior.
- Weight maps to: `strokeWidth` (thin→thick), `strokeOpacity`, and glow blur
  radius, each spring-smoothed so changes ease in over ~1s rather than snapping.
- `/api/usage` is polled on an interval (e.g. 60s); between polls, recency decay
  animates continuously client-side, so the map is always subtly shifting.

## Motion & arcs

- **Active-session arc (event-driven):** on an SSE `log_line` for agent X, a fast
  electric bolt races along X's trace from Vera outward. Color by `kind`:
  `trigger`→`arc`, `job`/`pass`→`volt`, `alert`→amber/`volt` hot. Bolt is a
  short-lived animated path (jittered polyline for the "electric" look).
- **Ambient shimmer (subordinate):** a faint pointillist glimmer travels only the
  *thickest* traces, so the map is never dead but idle motion never competes with
  real arcs.

### Mind's-eye gaze (literal iris, convolutional focus)

The center is a literal eye whose gaze is the peak of a blurred activity field —
a mind's eye watching the system, not a snap to the last event.

1. **Heat deposit:** each node holds an `activityHeat` scalar. An SSE event for a
   node adds heat at that node's position; `agent_activity.level` scales global
   deposit. Heat decays exponentially each frame.
2. **Convolution:** a small Gaussian kernel spreads each node's heat to its
   spatial neighbors, so focus lands on *regions* (a whole cluster lighting up
   pulls the gaze), not single points. This is the "convolutional filter of
   agent activity."
3. **Focus vector:** the iris looks toward the heat-weighted centroid / current
   peak of the blurred field: `focus = Σ(pos_i * heat_i) / Σ(heat_i)`.
4. **Saccade & dilate:** the iris rotates toward `focus` via a spring (visible
   saccades as activity moves); the pupil dilates with total heat; when heat is
   diffuse/low the gaze relaxes toward center. All spring-driven, outside React
   render.

## Component / file structure

Replace the single `NeuralHub.tsx` with a focused `hub/NeuralField/` folder:

| File | Responsibility |
|---|---|
| `NeuralField.tsx` | Orchestrator: subscribes to store slices, lays out clusters, renders center + nodes + traces + arcs |
| `clusterLayout.ts` | Pure fn: manifest agents → node positions grouped by `project` (radial clusters; agent + automation sub-nodes). Deterministic, unit-testable |
| `useUsageWeights.ts` | Fetch `/api/usage`, apply log-scale + recency decay, expose smoothed per-node weights |
| `useMindsEyeFocus.ts` | Maintain per-node activity heat, Gaussian convolution, focus vector + pupil dilation (motion values) |
| `IrisCore.tsx` | The literal iris/eye over `LiquidCore`; consumes focus vector + dilation |
| `ElectricArc.tsx` | The event-driven electric bolt primitive (jittered animated path) |

`LiquidCore` is retained as the molten center under the iris. `NeuralHub.tsx` is
deleted; wherever `App.tsx` mounts it, mount `NeuralField` instead.

## Testing

- **`clusterLayout.ts`** — unit tests: N agents across M projects produce M
  clusters; automations nest under their agent; positions are deterministic and
  non-overlapping within tolerance.
- **`useUsageWeights`** — unit: given fixture `/api/usage` payload, weights are
  log-scaled, recency-decayed, and normalized to 0..1.
- **`useMindsEyeFocus`** — unit: heat deposit + decay + convolution yields a
  focus vector pointing at the highest-activity region; diffuse input → centroid
  near center.
- **`/api/usage`** — unit: given fixture log files, counts fall inside the
  window and exclude older entries.
- **Visual smoke** — run the dashboard, confirm clusters render, a simulated
  `log_line` produces an arc, and the iris turns toward it.

## Out of scope

- Changing the automation tab (shelved separately; revisit after this ships).
- Persisting weights server-side beyond log-derived counts (the logs already are
  the persistence).
- 3D/WebGL — this stays 2D SVG/DOM + framer-motion, consistent with the current
  stack.

## Non-obvious risks

- **Node count:** 59 agents + automations ≈ 80–100 points. Layout must stay
  legible; cluster into projects and cap automation sub-nodes visually if a
  project is huge. Use `onlyRenderVisibleElements`-style discipline and keep arcs
  GPU-composited (transform/opacity only).
- **Arc storm:** a burst of `log_line` events could spawn many arcs; cap
  concurrent arcs (e.g. ring-buffer of active bolts) so motion stays readable.
- **`/api/usage` cost:** counting logs every poll must be cheap — cache ~60s and
  count by cheap means (line count / mtime), never parse full files per request.
