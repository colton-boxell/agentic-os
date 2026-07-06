# Mercurial Dashboard — 8-Agent Haiku Swarm Plan

Eight work packages sized for Haiku-class agents working **in parallel**. The
scaffold, theme, store, and bridge skeleton already exist — every WP extends a
working system. Contracts below are **locked**: an agent may not change another
WP's props, store slices, endpoint shapes, or `theme/tokens.ts` values. If a
contract is insufficient, the agent stops and reports rather than improvising.

## Shared ground rules (read first, every agent)

1. **Import all colors/springs from `src/theme/tokens.ts`** — never hardcode.
2. Animate **transform/opacity only**; springs from `tokens.ts` (`fluid`/`molten`/`snap`).
3. Subscribe to the store **via selectors** (`useMercurial((s) => s.x)`), wrap
   leaf components in `React.memo`.
4. High-frequency values follow the motion-value pattern documented in
   `docs/STATE_ARCHITECTURE.md` — never re-render per SSE event.
5. OS methodology is non-negotiable: manifest is agent-list truth; Vera's log
   is task truth; all model calls route through Hermes with `:free` models;
   Ren's rate limits apply; canvas edits stage, never apply directly;
   no SOUL edits; bridge stays 127.0.0.1-only.
6. Verify with `npm run build` (must be clean) before reporting done.

---

## WP1 — Shell, layout, responsiveness
**Files:** `src/App.tsx`, `src/styles/global.css`
- Polish the three-rail layout: collapsible sidebars (spring-animated width),
  breakpoints down to 1280px, focus states, keyboard nav between rails.
- Connection-lost banner (uses `system.connected` from store).
**Contract:** may not change store shape or any component's props.
**Done when:** rails collapse/restore fluidly; build clean; no layout shift on stream updates.

## WP2 — Theme & glass primitives QA
**Files:** `tailwind.config.ts`, `src/styles/global.css`, `src/theme/tokens.ts` (comments only)
- Extract `<GlassPanel>`, `<Vital>`, `<StatusDot>` into `src/components/primitives/`
  and refactor existing usages.
- Audit: no hardcoded hex outside tokens/tailwind config; ≤2 nested
  backdrop-filter layers anywhere; contrast pass on mercury text scales.
**Contract:** palette values are frozen (ember #FF6B1A · volt #FFD60A · arc #2E9BFF).
**Done when:** primitives adopted in all panels; grep finds no stray hex in components.

## WP3 — LiquidCore v2 (the molten heart)
**Files:** `src/components/hub/LiquidCore.tsx` only
- Upgrade blob rendering to true metaballs (offscreen canvas + threshold
  compositing, or WebGL fragment shader if it stays under ~150 lines).
- Color must lerp between `stateColor[state]` values on state change (no snap).
- Keep: visibilitychange pause, activity-scaled speed, dpr cap at 2.
**Contract:** props stay `{ state: SystemState; activity: number }`.
**Done when:** 60fps at 224px on integrated graphics; blobs visibly merge/split.

## WP4 — Task Ribbons v2 (interconnected data ribbons)
**Files:** `src/components/stream/TaskRibbons.tsx`, may add `src/components/stream/RibbonPath.tsx`
- Replace row list with flowing SVG ribbon paths: events on the same agent
  connect via bezier threads; kind = color (tokens), thickness = recency.
- Hover expands a glass tooltip with full log text; stream continues beneath.
**Contract:** reads only the `tasks` slice; ring buffer stays authoritative.
**Done when:** 24 visible events render < 4ms; threads connect same-agent events.

## WP5 — Automation Canvas: full node vocabulary + staging UX
**Files:** `src/components/canvas/*`
- Node palette drawer (drag to add): sensors `file_stale`, `log_failure`,
  `flag_newer_than_state` · actions `run_script`, `telegram_alert`,
  `hermes_workflow` · modifiers `throttle`, `priority` · `schedule` nodes
  (manifest scheduler.jobs, read-only in this WP).
- Node inspector panel (edit params in glass side sheet).
- "Stage changes" produces a rules.yaml-shaped diff preview modal before POST
  `/api/workflows/stage`; staged-state badge until applied.
**Contract:** POST body `{nodes, edges}` unchanged; **never** call `/api/workflows/apply`.
**Done when:** a new rule can be composed by drag-drop and lands as staged YAML
under `data/vera/staged_workflows/`, drift checker still exit 0.

## WP6 — Agent Sidebar & prompt pane v2
**Files:** `src/components/sidebar/*`
- Group agents by project (from id prefix); live schedule countdown chips;
  per-agent last-log-line (from `tasks` slice, filtered by agentId).
- Prompt pane: streaming render of `prompt_token` SSE events (request-id
  matched), history of the session's exchanges, quota-exhausted state that
  mirrors Ren's 429 messaging.
**Contract:** prompt endpoint shape fixed: POST `/api/agents/:id/prompt`
`{prompt}` → `{reply|queued}` + SSE `prompt_token {request_id, token, done}`.
**Done when:** tokens stream visibly when WP8 lands; graceful 501 until then.

## WP7 — Projects panel v2 + Command Veil v2
**Files:** `src/components/projects/*`, `src/components/command/*`
- Projects: expandable cards — data-domain freshness (mtime), owning agents
  (linked to sidebar selection), git last-commit line if the project is a repo
  (bridge adds `lastCommit` — coordinate contract addition with WP8).
- Command Veil: fuzzy match, recent-commands memory (localStorage), actions:
  "prompt <agent>…" inline (routes to WP6 pane), "stage workflow", "switch tab".
**Contract:** may extend `/api/projects` response only additively.
**Done when:** ⌘K → type 3 chars → Enter reaches any agent or view in <200ms.

## WP8 — Bridge hardening: Hermes prompting, Ren limits, workflow apply
**Files:** `server/agentic-bridge.mjs` (may split into `server/lib/*.mjs`)
- `POST /api/agents/:id/prompt`: read manifest entry → compose SOUL (+MEMORY
  first 2KB) → spawn `hermes chat -Q -q <prompt> -m <:free model>` →
  stream stdout as `prompt_token` SSE events. **Discard partial output on
  non-zero exit** (same contract as `hermes_call_with_retry` in
  `/opt/data/agentic-os-root/system/scripts/lib/common.sh`).
- Rate limiting: 3s min gap + read Ren's `_quota` from
  `/opt/data/agentic-os-root/workspace/network_coordinator/state.json`; reject with 429 JSON
  when depleted. Never write Ren's state file.
- `POST /api/workflows/apply`: newest staged file → validate against rules.yaml
  schema → write rules.yaml + manifest scheduler.jobs + crontab **together** →
  run `check_scheduler_consistency.py`; non-zero → roll back all three, 409.
- Add `lastCommit` to `/api/projects` (for WP7).
**Contract:** all endpoint shapes above are frozen; bridge stays 127.0.0.1.
**Done when:** live prompt round-trip to a `:free` model streams tokens; a
staged rule applies with drift checker green; a forced-drift apply rolls back.

---

## Integration order

WP2 → (WP1, WP3, WP4, WP5, WP6, WP7 in parallel) → WP8 last (touches OS files;
gets a code review before its apply path is enabled).

## Acceptance (whole swarm)

`npm run build` clean · bridge + dev server run together · hub reacts to a live
Vera pass · agent prompt streams · staged workflow applies cleanly · drift
checker exit 0 · no console errors over a 30-minute session.

---

## Robustness additions (assigned to WPs)

- **WP8 — SSE resilience:** client exponential backoff on `EventSource` errors;
  on reconnect, re-fetch snapshots and resume log tail via `Last-Event-ID`
  (bridge tracks per-client `logOffset`) so no log lines are lost in the gap.
- **WP8 — stage validation:** validate `{nodes, edges}` against the rules.yaml
  schema BEFORE writing a staged file; reject malformed graphs with 422.
  Rotate `data/vera/staged_workflows/` — keep newest 20, delete older.
- **WP8 — auth token:** shared-secret header (`X-Mercurial-Token`, value from
  `/opt/data/.env`) required on all POST endpoints. Even localhost-only, this
  stops other local processes from spending Ren quota via the prompt route.
- **WP8 — health endpoint:** `GET /api/health` → `{ok, clients, watchers,
  quota_remaining}`; non-200 or unreachable = failure.
- **Ops (not swarm — 10 min with existing patterns):** supervise the bridge via
  cron `@reboot` + `with_lock` from `lib/common.sh` (or a systemd unit);
  register it in `manifest.json scheduler.jobs` so the drift checker owns it;
  add a bridge check to `pipeline_status.sh` (curl `/api/health`, one Telegram
  alert on failure, per the reliability contract).

## Usability additions (assigned to WPs)

- **WP1 — header quota gauge:** persistent arc→ember gradient bar fed by
  `system.quotaRemaining` (already streaming) — quota visible at a glance, not
  only in the prompt pane.
- **WP1 — Vera countdown:** "next pass in Xm" in the header, derived from the
  cron windows (*/10 6-14, hourly otherwise, Edmonton time).
- **WP4 — ribbon filtering:** clicking an agent in the sidebar filters the task
  stream to that agent (`selectedAgentId` is already in the store); clear-filter
  chip when active.
- **WP5 — staged-changes badge:** volt dot on the Automation tab whenever
  unapplied files exist in `staged_workflows/` (bridge adds a count to
  `/api/health` or a `staged_count` SSE field) so edits don't get forgotten.
- **WP1 — mobile/tablet read-only view:** below 900px collapse to a single
  column (hub + stream only, no canvas/prompting) — a richer phone-glance
  alternative to Telegram digests.
