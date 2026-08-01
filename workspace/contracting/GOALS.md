# GOALS — Contracting Lead Engine

## Status: MOTHBALLED (2026-07-31)

## Goal
Sell qualified homeowner electrical-trade leads (EV chargers, solar hookups, hot tub circuits, panel upgrades — Edmonton) to local contractors per-lead or on retainer. Bridge business now; shop order book in 2030.

Scope widened 2026-07-30 from EV-only, per `data/sales/markets/contracting_ev_chargers_brief.md`: the qualify gate's supply is genuinely broader than EV chargers (79% of scraped volume is permit-sourced solar/hot-tub/panel work), so the product description now matches what's actually being generated instead of overclaiming EV-only intent. Internal config (`niche: ev_chargers`) and the scoring code are unchanged — this is a positioning update, not a gate fix.

## Done when
- [x] Niche brief written to data/sales/markets/ and niche ratified by Colton
      (`data/sales/markets/contracting_ev_chargers_brief.md`, 2026-07-29)
- [ ] Loop runs 7 consecutive days with structured logs and zero silent failures
- [ ] >=10 qualified leads/week in the chosen niche
- [ ] First outreach approved via Telegram digest and sent
- [ ] One contractor paying per-lead or retainer by 2026-09-30 — else written post-mortem (docs/TODO.md gate)

## Post-mortem (2026-07-31, ahead of the 2026-09-30 gate)

**Decision:** Colton mothballed this project 2026-07-31. Vera's contracting triggers
(`contracting_scan`, `contracting_qualify`, `contracting_rainmaker`,
`contracting_silent_failure`) are commented out in `system/vera/rules.yaml`;
all three `contracting.*` agents are `status: deprecated` in
`system/manifest.json`. No outreach was ever sent — the 2 drafts in
`data/contracting/outreach/pending/` were caught and held before send.

**Why, in order of how it unraveled:**

1. **79% of "leads" were permit-sourced, and permits are post-decision.** In
   Edmonton, permits for licensed trade work (solar PV, panel upgrades) are
   normally pulled by the installing contractor as part of the job, not by a
   homeowner still shopping. By the time a permit lands in the open-data
   feed, the job is very likely already awarded — possibly to a competitor
   of whoever we'd pitch it to. Selling "I have a qualified homeowner
   request" against a permit record is, at best, stale information; at
   worst it torches trust with the first contractor who checks.

2. **The genuine pre-decision signal (Reddit/Kijiji) was much smaller than
   reported.** The niche brief counted "15 reddit leads" over 14 days, but
   that was inflated by the scanner re-discovering the same live threads
   daily and an LLM rewriting the summary each time. Deduped by underlying
   URL: only 7 real homeowner threads in 14 days, plus 2 entries that
   turned out to be test-fixture placeholders (`reddit.com/.../comments/abc`,
   a fake kijiji `adId=1111`) that had been silently polluting the pipeline
   since 2026-07-16 — removed 2026-07-31.

3. **The only valuable source went dark with no fallback.** Firecrawl
   (free plan) started returning `402 Payment Required` on 2026-07-28.
   `firecrawl_scrape()` has a crawl4ai fallback (used by permits and
   kijiji), but `firecrawl_search()` — the only path to reddit — does not.
   Result: zero reddit signals for 4+ consecutive days
   (`signals_2026-07-28.json` through `signals_2026-07-31.json`), with no
   silent-failure alert because the permit lane kept the signals/ directory
   "fresh" and masked the outage.

**Net:** even before the Firecrawl outage, the real product was ~0.5
genuine leads/day dressed up as ~9/day by permit padding and duplicate
counting. That's not enough supply to build a paid lead business on, and
buying it back with a paid Firecrawl plan doesn't fix the deeper problem —
permit data was never sellable, and Reddit/Kijiji volume alone is too thin.

**Revival criteria:** access to a real business network (Colton named BNI
Canada) that gets in front of contractors directly, replacing the "cold
open outreach to prospected companies" pitch that was never tested. Until
then, don't re-enable the Vera triggers or re-activate the manifest agents.
