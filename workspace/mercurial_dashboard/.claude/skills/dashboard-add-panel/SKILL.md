---
name: dashboard-add-panel
description: Use whenever someone asks to add a new visualization, chart, panel, metric view, or data surface to the Mercurial dashboard (workspace/mercurial_dashboard) — including phrases like "visualize X on the dashboard," "add a chart for Y," "show Z in mercurial," or "brainstorm ways to display system activity." Also use proactively before writing any chart/graph code in this project, even if the user doesn't say "dashboard" explicitly, since this project has strict conventions (no charting library, mtime-cached endpoints, tab-vs-mode-pill placement rules) that are easy to violate by improvising from scratch. Read this before PATTERNS.md if both seem relevant — this skill is the workflow, PATTERNS.md is the reference it points into.
---

# Dashboard — Add a Visualization Panel

## Why this exists

Built 2026-09-03 while adding an "activity" view (pulse heatmap + run
swimlane + per-agent stats) to the agents tab. The naive approach —
new top-level tab, add a charting library, poll the raw 6MB
`events.jsonl` from the browser — would have violated three separate
conventions this project has already settled. This skill is the workflow
that avoids redoing that discovery every time.

## Step 1 — find out what data actually exists before designing anything

Don't assume a data source's shape; a surprising number of "obvious" panels
turn out to have zero backing data, or richer data than expected. Two
things to check in parallel (use Explore/general-purpose subagents if the
scope is uncertain):

- **What's already computed server-side but unused.** Grep the endpoint
  list at the top of `server/agentic-bridge.mjs` against what `src/`
  actually fetches (`grep -rn "fetch('/api" src/`). `/api/usage` and
  `/api/graph` existed unused for a long time — always check for this
  before proposing a new endpoint that duplicates one.
- **What the raw data actually looks like.** `system/logs/events.jsonl`
  (uniform 7-field schema, `run_id` pairs `run_start`/`run_end` so
  durations fall out for free) is the one genuine time-series in this OS;
  most other logs are prose or need per-file regexes. Sample real lines
  (`head`/`tail`/`python3 -c "import json..."`) rather than guessing field
  names — schemas drift.

## Step 2 — read PATTERNS.md, don't rediscover its rules

`PATTERNS.md` in this project root is authoritative and current. The rules
that are easiest to violate by instinct:

- **No charting library is installed** (`three`/`@react-three/fiber` for
  the 3D hub, `@xyflow/react` for node graphs — nothing for bar/line/heat
  charts). Hand-roll SVG matching `theme/tokens.ts` (`palette`, `springs`,
  `fades`) rather than reaching for Recharts/D3/Chart.js. A day×hour
  heatmap or a duration-bar swimlane is ~60-90 lines of plain `<rect>`/
  `<text>` — genuinely less code than wiring a library for a shape (Gantt
  bars, heatmap grids) most chart libraries don't have clean defaults for
  anyway.
- **Prefer extending an existing tab's mode pills over adding a new
  top-level `centerTab`.** `AgentChat.tsx`'s `chatMode` union
  (`'single' | 'broadcast'`) was the natural home for a read-only
  "activity" mode — one more union member, one more pill, hide the
  chat-only input bar when active. A brand new tab means touching
  `store.ts`'s `centerTab` union *and* `App.tsx`'s nav array, label map,
  narrow-screen disable list, and render-branch chain — only justified
  when the new view genuinely doesn't fit any existing tab's frame. Ask
  which fits before defaulting to a new tab.
- **Never fetch a big log file into the browser.** Every existing view
  (`/api/graph`, `/api/streamnet`, `/api/finance/streams`) computes its
  payload server-side. Follow the `getGraph()` mtime-cache pattern in
  `agentic-bridge.mjs`: stat the source file, compare `mtimeMs` against a
  module-level cache var, only recompute on change. Put the actual parsing
  logic in a new pure `server/<name>.mjs` helper (bridge handler stays
  `parse → validate → delegate → send`, per PATTERNS.md's own rule), and
  cap any per-item array in the response (e.g. last N runs) so the payload
  stays small regardless of how much history the source file holds.

## Step 3 — build and verify, in this order

1. Pure helper module (`server/<name>.mjs`) + a `node:test` file under
   `tests/<domain>/` — this is the only place bugs in bucketing/pairing
   logic are cheap to catch. `RunTracker`/`parseEventLine` in
   `server/events.mjs` are already built for pairing `run_start`/`run_end`
   by `run_id` — reuse them rather than re-parsing.
2. Wire the route in `agentic-bridge.mjs`: add to the header comment's
   endpoint list, the mtime-cache getter, and the route handler — three
   small edits, not one.
3. Frontend: a `<name>Data.ts` fetch wrapper (mirrors
   `streamNetData.ts`), the SVG component(s), and the panel that polls
   it (`useEffect` + `setInterval(poll, 30000)` + cancelled-flag cleanup —
   copy the exact idiom from `PipelineCanvas.tsx`, don't reinvent it).
4. `npx tsc --noEmit`, then `npm run build`, then `node --test
   tests/*/*.test.mjs` — run all three every time; a passing build can
   still hide a broken test, and vice versa. Pre-existing failures
   unrelated to your change do happen in this repo (check the failing
   test's path against what you touched) — don't let them block an
   otherwise-clean change, but don't ignore new ones either.
5. Smoke-test the endpoint against real production data before calling it
   done: start the bridge (`OS_ROOT=/opt/data/agentic-os-root node
   server/agentic-bridge.mjs &`) and `curl` the new route. Synthetic test
   fixtures catch logic bugs; only real `events.jsonl` catches "this field
   is sometimes null in practice" surprises.

## Step 4 — deploy

Both services are cron-supervised (`bridge_watchdog.sh` /
`frontend_watchdog.sh`, every 10 min) — see `DEPLOYMENT.md`. Practical
consequence: **check before restarting anything.**

```bash
ps aux | grep -E "agentic-bridge|frontend-server" | grep -v grep
curl -s http://127.0.0.1:8787/api/health
```

- `npm run build` regenerates `dist/` with Vite content-hashed filenames —
  the running frontend-server reads `dist/` from disk per-request with no
  in-memory cache, so a fresh build is live immediately with **no restart
  needed**, and there's no stale-cache risk since old and new asset
  filenames never collide.
- The bridge process, however, has the new route code loaded only if it
  was started (or restarted) after your edit. If a stray manual test
  process is occupying :8787, the watchdog will kill and replace it with
  the supervised one within 10 minutes anyway — don't fight it by manually
  restarting unless you need the new code live immediately.
- Never blind-restart a bridge/frontend process on faith that it's stale —
  confirm first (`curl` the new endpoint), since these are shared,
  currently-serving processes, not disposable dev servers.

## Reference

`PATTERNS.md` (this project root) for full conventions. Worked example:
the "activity" mode — `server/activity.mjs`, `server/agentic-bridge.mjs`'s
`getActivity()`, `src/components/activity/*`, `src/components/chat/
AgentChat.tsx`'s `chatMode` extension, `tests/activity/
build-activity.test.mjs`.
