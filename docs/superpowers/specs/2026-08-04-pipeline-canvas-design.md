# Pipeline Canvas — Design

## Context

The Automation tab's three modes today are: `signal-chain` (per-agent
fetch→infer→emit→write, live from `events.jsonl`), `rules` (Vera's
`rules.yaml` editor), and `n8n` (read-only webhook panel). None of them show
the thing the portfolio actually runs on: money. A per-stream revenue/cost
ledger (`data/finance/{revenue,cost}_ledger.csv` → `streams_pnl.json`) shipped
2026-08-04, closing the "allocator has no numbers" gap identified when
reviewing the OS's money-generating structure — but nothing surfaces it.

Separately, working Payhip/GA4 traffic data already exists
(`workspace/research_synthesis/tools/payhip_ga4.py`, weekly
`marketing/analytics/ga4_*.json` snapshots) but has never been shown anywhere.
A Playwright-based Payhip scraper (`payhip_analytics.py`) also exists but is
blocked by Cloudflare and out of scope here — GA4 is the working source.

### Decisions (user-confirmed)

1. **Replaces `signal-chain`**, doesn't sit alongside it. The per-agent
   op view isn't lost — its data (the `agents`/`chains`/`lastToolCall` store
   slices, already live over the existing websocket) is reused inside this
   view's Substrate layer, just rendered as a compact list instead of owning
   the whole canvas.
2. **Full 5-layer shape** from the original ASCII sketch: Allocator → Streams
   → Pipeline stages → Substrate (agents) → Clock. Wired wherever real data
   already exists; rendered as static structural labels where it doesn't
   (there is no per-stage event taxonomy yet — only Ledger and the board's
   Approve gate have live counters today).
3. **Substrate agent roster: collapsed by default**, expands in place to the
   full ~60-row list on click. At full width it's the same density
   `SignalChainCanvas` used; collapsed it's a one-line summary so it doesn't
   dominate a page that has four other layers to show.
4. **GA4/Payhip data attaches to the `products` stream card**, fetched on
   click, not polled — it only changes weekly.
5. **Streams are data-driven, not hardcoded** — the frontend renders
   whatever keys `GET /api/finance/streams` returns. Adding a stream is a
   one-line edit to `ledger.py`'s `STREAMS` list; no frontend change.
   Removing one stops it appearing in future reports but does not touch its
   historical CSV rows — they simply drop out of the aggregate rather than
   erroring or being deleted. Archival tooling is out of scope until someone
   actually needs to remove a stream with history.

---

## Architecture

Plain CSS/Tailwind layout, not ReactFlow — this view is read-only and
non-spatial (nobody drags a stream card), so ReactFlow's node/edge/pan/zoom
machinery buys nothing that Tailwind flex/grid doesn't give for free. Matches
`N8nPanel`'s existing precedent (plain divs, `StatusDot`, polling
`useEffect`) rather than `AutomationCanvas`/`SignalChainCanvas`'s node-graph
approach.

- **`AutomationCanvas.tsx`** — rename the `signal-chain` mode literal to
  `pipeline` throughout (type union, button label, tooltip text, render
  branch). `rules` and `n8n` modes and their code are untouched.
- **`PipelineCanvas.tsx`** (new) — five stacked `<section>` bands, top to
  bottom: Allocator, Streams, Pipeline stages, Substrate, Clock.

## Components

- **Allocator band** — one line: Vera `lastPass`/`triggersToday` (from the
  store, already live) + `docs/TODO.md` last-modified timestamp (new
  `todo_updated_at` field appended to the existing `GET /api/health`
  response — cheapest option for one timestamp, not a new endpoint).
- **Streams band** — one card per key in `GET /api/finance/streams`'
  response, showing 30d/YTD/lifetime net. The `products` card is clickable:
  expands to show GA4 sessions/pageviews/referrers + latest webhook sale
  (if any), lazily fetched from `GET /api/finance/product-analytics` on
  first click, cached in component state after that.
- **Pipeline stage row** — six static labeled boxes (Sense · Qualify ·
  Produce · Approve · Deliver · Bill→Ledger). Approve shows a live pending
  count reusing the existing `GET /api/todos/proposals` response
  (`.length`) — no new endpoint. Bill/Ledger reuses the same `streams` fetch
  the Streams band already made (lifted to the parent, passed down — one
  request, not two).
- **Substrate band** — collapsed: `"{n} agents · {m} active"` summary line
  computed from the store's `agents`/`chains`. Click expands to the full
  list, each row `{dot} {agent.id} {lastOp}` — same underlying data
  `SignalChainCanvas` rendered, no new data plumbing, just a denser text
  presentation instead of ReactFlow nodes.
- **Clock band** — same Vera `lastPass` as Allocator, framed as
  `cron → Vera → triggers → agents → logs`, with the idle/sensing/acting
  label already derived server-side in `emitVeraState()` and carried in the
  store's `veraState` field — no re-derivation on the frontend.

## Data flow

| Data | Source | Fetch pattern |
|---|---|---|
| Vera lastPass/triggersToday/veraState | store (websocket, existing) | none — already live |
| Agent roster + ops | store (websocket, existing) | none — already live |
| Per-stream revenue/cost/net | `GET /api/finance/streams` (new) | polled 30s, matching `N8nPanel`'s `POLL_MS` |
| Approve-gate pending count | `GET /api/todos/proposals` (existing) | polled 30s |
| `docs/TODO.md` freshness | `GET /api/health` (extended) | polled 30s (already polled today) |
| GA4 + Payhip sale detail | `GET /api/finance/product-analytics` (new) | fetch-once-on-click |

## New backend endpoints (`agentic-bridge.mjs`)

Follows the file's existing `async function getX() {...}` + one-line route
registration exactly — no new routing abstraction:

```js
if (req.method === 'GET' && url.pathname === '/api/finance/streams')
  return send(res, 200, await getFinanceStreams());
if (req.method === 'GET' && url.pathname === '/api/finance/product-analytics')
  return send(res, 200, await getProductAnalytics());
```

- **`getFinanceStreams()`** — reads `data/finance/streams_pnl.json`. If
  missing (fresh deployment, cron hasn't run yet), shells out once to
  `python3 workspace/accounting_and_forecast_new/scripts/ledger.py report`
  then re-reads. Any failure returns the same all-zero per-stream shape
  `ledger.py` itself produces for an empty ledger — never a 500. This
  mirrors the fail-soft convention already established in
  `finance_weekly_snapshot.sh`.
- **`getProductAnalytics()`** — reads the lexically-latest `ga4_*.json` in
  `workspace/research_synthesis/marketing/analytics/` (filenames are
  `ga4_YYYY-MM-DD.json`, so max() by name is correct) plus `sales.json`.
  Missing files → `{ sessions: null, pageviews: null, referrers: [], sales: [] }`,
  not an error.
- **`getHealth()`** — extended with one field, `todo_updated_at`, from
  `fs.stat(docs/TODO.md).mtime`.

## Error handling

Each new fetch follows `N8nPanel`'s existing convention: a failed
`/api/finance/*` call sets that one band to an "unavailable" state inline;
it never blocks the other four layers from rendering. Same principle as the
cron script's fail-soft ledger rollup.

## Testing

- Backend: exercise `getFinanceStreams()` and `getProductAnalytics()`
  against the real (mostly-empty) files on disk, confirming both the
  present-file and missing-file paths return valid, never-throwing shapes.
- Frontend: manual — dev server, Automation tab → pipeline mode, confirm all
  5 bands render, Substrate expand/collapse works, clicking the `products`
  card loads GA4 detail, and that `rules`/`n8n` modes are unaffected by the
  rename.
