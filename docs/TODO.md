<!-- human-locked -->
# TODO — Portfolio priorities (written 2026-07-04)

Goal of this deployment: wealth creation and lifestyle optimization. This file
ranks what to build, what to pause, and what to fix, based on revenue data as of
2026-07-04. Re-derive the ranking monthly from actual numbers — do not treat
this file as permanently true. When a task completes, mark it done with a date;
when the end-of-July funnel review happens, rewrite the whole file.

## Ground truth used for this ranking (verify before acting)

- Chinook Brief (research_synthesis): pre-revenue. 86 Payhip store views, 0 sales
  (source: `/opt/data/projects/research_synthesis/marketing/MEMORY.md`).
- Trading: paper only. 2 trades, both $0 PnL
  (`/opt/data/projects/trading/performance_log.csv`), no-signal counter at 84
  (`/opt/data/projects/trading/no_signal_count`).
- Amazon storefront: one research run (2026-W26 in
  `/opt/data/projects/amazon_storefront/products/`), nothing listed.
- Career: 4th-year apprentice, Red Seal Jan 2027 — the dominant income line.
  Career agents are the highest-ROI automations; do not deprioritize them.

---

## P1 — Build next

### 1. Chinook Brief conversion fix (nearest dollar)
The only stream with live funnel data. 86 views → 0 sales is a conversion
problem (listing page / price / offer), not a traffic problem. Benchmarks in
`/opt/data/projects/research_synthesis/marketing/SOUL.md`: storefront-to-sale
should be 2–5%.

- [ ] Pull Payhip analytics (views, clicks, geography) ahead of the funnel
      review scheduled for end of July 2026.
- [ ] Rewrite the Payhip listing copy against the SOUL benchmarks. Current
      approved copy: `/opt/data/projects/research_synthesis/product/payhip_listing_paper2_APPROVED.md`.
- [ ] Propose a low/zero-price lead magnet (e.g. Paper 1 free) to get first
      conversions and social proof. Draft it; Colton decides pricing.
- Constraint: "The Chinook Brief" is the series brand — it appears on the cover
  and all copy from Paper 2 onward. `/stop-slop` is mandatory on all prose.

### 2. Revenue ledger per stream (measurement gap)
Nothing in the OS measures what the deployment earns. Without this, portfolio
ranking is archaeology instead of a report.

- [ ] Extend the finance pipeline (`/opt/data/projects/accounting_and_forecast`,
      weekly cron `finance.pipeline`, Sun 18:30) with a per-stream P&L file —
      one row per income stream per month, manual entries acceptable at first.
- [ ] Suggested location: `/opt/data/agentic-os-root/data/finance/stream_ledger.csv`
      with columns `month,stream,revenue,cost_estimate,notes`.
- [ ] Add a Vera rule idea (do NOT apply without Colton's approval — staging
      only): flag any stream with 90+ days of $0 revenue.

### 3. Agentic OS Starter Kit — choose listing platform and publish
Kit is packaged, smoke-tested, and board-approved (copy in `workspace/cto_new/copy/`).
Blocked on one human decision: where to sell it.

- **Finding (2026-07-10):** cto.new is an AI dev tool (Engine Labs), not a digital
  product marketplace. Their "marketplace" lists AI agent team configurations, not
  software downloads. Can't list a $79 CAD file download there as-is.
- **Option A — Payhip** (recommended): zero monthly fee, 5% per sale, used for
  Chinook Brief already. Fastest path to live. Add listing at payhip.com/seller.
- **Option B — LemonSqueezy / Gumroad**: similar economics, wider discovery surface.
- **Option C — cto.new team marketplace reframe**: list kit as a purchasable "agent
  team" configuration. Different product shape; price point TBD; no file download UX.
- [ ] Decide platform. Update `workspace/cto_new/SOUL.md` with choice.
- [ ] Paste `workspace/cto_new/copy/listing_draft.md` into the chosen platform and publish.
- [ ] Replace `[Link to kit on cto.new]` in `copy/linkedin_post.md` with real URL, then post.
- Constraint: LinkedIn post is board-approved; only the URL placeholder remains.

### 4. Amazon storefront — ship one listing or park it
Bootstrapped 2026-06-23, one research run since. Give it a deadline.

- [ ] Have `storefront.scout` (weekly cron, Sun 08:00) produce a shortlist with
      real FBA margin math from the W26 research in
      `/opt/data/projects/amazon_storefront/products/`.
- [ ] If economics don't clear by 2026-07-18: set the project status to
      `backburner` in its PROJECT.yaml and note the reason in its MEMORY.md.

---

## P2 — Fix (hygiene, small but real)

- [ ] **Social post pipeline — disable automated Hermes calls.** As of 2026-07-07,
      the pipeline fails to cleanly extract Hermes output (UI noise, tool menus,
      metadata pollute the response). Attempted fixes (stderr redirect, output
      filtering, aggressive regex) are fragile and break on each Hermes update.
      Root cause: `hermes chat -Q` does not suppress tool/skill listings to stdout.
      **Solution**: disable automated reviewer calls; manual draft review + copy
      instead. Route drafts to Colton for approval; send via Telegram when ready.
      Script location: `/opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh`.
      Affects: LinkedIn post automation (currently every-other-day cron).
      **Workaround in place**: drafts pool is working; manually send best draft
      each cycle.
- [ ] **`career_priya_stale` trigger spam.** Vera has fired this hourly for 3+
      days (see `system/vera/state.json` triggers_issued). Either Priya's
      script (`/opt/data/projects/scripts/career_market_search.sh`, cron 10:00
      daily) is failing silently or the staleness window in Vera's rules is
      miscalibrated. Diagnose which; fix that one thing. ~20 minutes.
- [ ] **Petty cash scout cadence.** Runs 5×/day weekdays
      (`petty_cash.scout`, cron `0 8,11,14,17,20 * * 1-5`). Check its recent
      output for a single actionable pick; if none, cut to 1×/day. Cadence
      changes go through the manifest + crontab together so the drift checker
      (`system/scripts/check_scheduler_consistency.py`) stays green.

---

## P3 — Decision gate

- [ ] **Trading: generate information or go quiet.** 84 consecutive no-signal
      periods means entry thresholds never fire — paper trading with zero fills
      validates nothing. One experiment: widen entry params enough to produce
      paper fills for 4 weeks, then evaluate the edge from
      `performance_log.csv`. If it doesn't validate by ~2026-08-01, drop
      `trading.counsel` from 5-minute cadence to a weekly scan. Do not write
      more engine code before this gate.

---

## Backburner (deliberate, not neglect)

- **Mercurial dashboard** — complete as of 2026-07-04 (8-WP swarm shipped,
  commit d1ccd19). Observability, not income. No v2 unless something breaks.
- **Martial arts wiki / BJJ course** — no agent, no pipeline. Revisit only if a
   stream produces revenue and frees attention.
- **USB boot blockers** (stop-slop embedded git repo) — ops chore, zero wealth
  impact.

## Do not touch (working, high value)

- Career agents (Jordan/Priya/Marcus/Dana/Sam) — highest ROI per token; the Red
  Seal → $110k–140k track is the wealth engine.
- Finance pipeline — the measurement layer; P1.2 builds on it.
- Grocery/meal planning, daily brief — lifestyle optimization that already works.

---

## Standing constraints for any agent acting on this file

- Free-tier (`:free`) OpenRouter models only; all inference through Hermes.
- Manifest (`system/manifest.json`) is agent-list truth; Vera's log is task
  truth. Read `system/policies/global.md` before any external action.
- Canvas/workflow edits stage only; never auto-apply. No SOUL.md edits.
- Anything spending money or publishing externally: propose, don't execute.
<!-- /human-locked -->
