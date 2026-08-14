<!-- human-locked -->
# TODO — Portfolio priorities (rewritten 2026-07-11)

Goal of this deployment: wealth creation and lifestyle optimization. This file
ranks what to build, what to pause, and what to fix. Rewritten 2026-07-11 after
the strategy review: the business is the trade — Red Seal → journeyman years →
Master Electrician (~Jan 2030) → contracting company with employees, with a
lead-generation engine built now as the bridge business. Digital streams are
harvested or gated, not grown. Re-derive monthly from actual numbers.

## Ground truth used for this ranking (verify before acting)

- Career: 4th-year apprentice, Period 4 complete July 2026, Red Seal IP exam
  Jan 2027 — the dominant income line and the critical path.
- Alberta regulatory gates (verified 2026-07-11, Safety Codes Council): Master
  Electrician requires 3 years as a certified journeyman within the previous 5,
  then the ME exam. Earliest eligibility ~Jan 2030. Contracting under Colton's
  own ticket is impossible before then; lead generation requires no license.
- Chinook Brief (research_synthesis): pre-revenue. 86 Payhip store views, 0
  sales (`workspace/research_synthesis/marketing/MEMORY.md`).
- Trading: paper only. 2 trades, both $0 PnL; no-signal counter 84+
  (`workspace/trading/performance_log.csv`, `workspace/trading/no_signal_count`).
- Amazon storefront: one research run, nothing listed; gate was 2026-07-18.
- Lifetime revenue across all digital streams: $0.

---

## P1 — Build next

### 1. Red Seal exam engine (protects the entire plan)

A failed January sitting delays the Red Seal → Master → shop chain by months.
Highest-ROI use of frontier models available.

- [x] Extend the exam-generator skill from the Period 3 bank (NAIT A03C0304) to
      full Red Seal IP scope: question banks per CEC section + all four periods,
      answer keys, weakness tracking per topic.
- [x] Add a spaced-repetition drill cadence (weekly cron acceptable) with results
      logged so weak areas are measurable, not felt.
- [x] Same infrastructure, second target: Network+ drill bank for the Q3 exam.
- Done when: Colton is drilling generated exams weekly and per-topic scores are
  being recorded somewhere greppable.

### 2. Contracting lead engine — Phase 1 feasibility and first dollar

Lead generation for Edmonton-area electrical contractors: legal today, monetizes
the OS's actual skills (search, scraping, SEO, content, automation), and becomes
the shop's order book in 2030. Demand before payroll.

- [x] Market scan: Edmonton/area residential-service electrical contractors —
      who advertises, who ranks, what niches are underserved (EV chargers, panel
      upgrades, aluminum-wiring remediation, hot tubs, suite conversions). Priya's
      tooling and Ren/Firecrawl can do this within existing boundaries.
- [x] Pick ONE niche and one geography (EV chargers, Edmonton — ratified
      2026-07-29). Write the finding as a one-page brief with lead economics
      (typical per-lead and retainer pricing, competitor set: Google LSA,
      HomeStars, local SEO shops) —
      `data/sales/markets/contracting_ev_chargers_brief.md`.
- [x] Create `workspace/contracting/` (SOUL.md, GOALS.md, PROJECT.yaml per
      docs/PROJECT_TEMPLATE.yaml) once the niche is chosen — not before.
- [ ] Build the minimum demand asset for that niche (landing page + intake +
      local SEO basics). Colton approves anything published externally.
- Validation bar: one contractor paying per-lead or on retainer. If no paying
  contractor conversation by 2026-09-30, write up why and re-decide.
- Constraint: no spend and no external publishing without Colton's approval
  (global policy). All prose through /stop-slop.

### 3. Revenue ledger per stream (measurement gap — carried over)

- [ ] Extend the finance pipeline (`workspace/accounting_and_forecast` domain,
      weekly cron `finance.pipeline`, Sun 18:30) with a per-stream P&L file —
      one row per income stream per month, manual entries acceptable at first.
- [x] Location: `/opt/data/agentic-os-root/data/finance/stream_ledger.csv`,
      columns `month,stream,revenue,cost_estimate,notes`. Include `career` and
      `contracting_leads` as streams from day one.
- [ ] Vera rule idea (staging only, do NOT apply without approval): flag any
      stream with 90+ days of $0 revenue.

---

## P2 — Harvest and hygiene (bounded effort, then hands off)

- [x] **Starter Kit — ship it.** Payhip (Option A, decided). Paste
      `workspace/cto_new/copy/listing_draft.md`, publish, fill the URL into
      `copy/linkedin_post.md`, post (board-approved). Then done — no v2; treat
      revenue as found money in the ledger.
- [ ] **Chinook — one play, then the gate.** Execute the lead magnet (Paper 1
      free) and the listing rewrite once. End-of-July funnel review decides:
      person-branded trade/AI niche pivot or park. No third option, no further
      listing iterations on a zero-signal funnel.
- [x] **`career_priya_stale` trigger spam.** Vera firing hourly for days —
      either `career_market_search.sh` (cron 10:00 daily) fails silently or the
      staleness window is miscalibrated. Diagnose which; fix that one thing.
      Matters more now: Priya's tooling feeds the contracting market scan.
- [ ] **Social post pipeline — disable automated Hermes reviewer calls** (known
      fragile extraction). Manual draft review + copy; drafts pool already works.
      Script: `workspace/scripts/social_post_pipeline.sh`.

---

## P3 — Decision gates (calendar-owned, not effort-owned)

- [ ] **Trading, 2026-08-01:** widened-param experiment either produced paper
      fills worth evaluating or it didn't. No validated edge → `trading.counsel`
      drops to weekly scan. No new engine code either way.
- [ ] **Storefront, gate date 2026-07-18:** if FBA margin math didn't clear,
      set status `backburner` in PROJECT.yaml with the reason in MEMORY.md.
- [ ] **Chinook, end of July 2026:** see P2 — pivot or park.
- [ ] **Contracting Phase 1, 2026-09-30:** paying contractor or written
      post-mortem and re-decision.

---

## Backburner (deliberate, not neglect)

- **Mercurial dashboard** — complete 2026-07-04. Observability, not income.
- **Martial arts wiki / BJJ course** — revisit only when a stream produces
  revenue and frees attention.
- **Petty cash / strategies pipeline** — superseded by the contracting lead
  engine as the gap-closing stream; do not start new sessions.
- **USB boot blockers** — ops chore, zero wealth impact.

## Do not touch (working, high value)

- Career agents (Jordan/Priya/Marcus/Dana/Sam) — highest ROI per token; now
  also the intelligence layer for the contracting market scan.
- Finance pipeline — the measurement layer; P1.3 builds on it.
- Grocery/meal planning, daily brief — lifestyle optimization that already works.

---

## Standing constraints for any agent acting on this file

- Free-tier (`:free`) OpenRouter models only; all inference through Hermes.
- Manifest (`system/manifest.json`) is agent-list truth; Vera's log is task
  truth. Read `system/policies/global.md` before any external action.
- Canvas/workflow edits stage only; never auto-apply. No SOUL.md edits.
- Anything spending money or publishing externally: propose, don't execute.
- Master Electrician timeline facts above were verified 2026-07-11; re-verify
  against the Safety Codes Council before any incorporation decision.
<!-- /human-locked -->
