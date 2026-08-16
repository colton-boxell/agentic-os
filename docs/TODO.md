# TODO — Portfolio priorities (rewritten 2026-08-15)

Goal of this deployment: wealth creation and lifestyle optimization. This file
ranks what to build, what to pause, and what to fix. Rewritten 2026-08-15 after
the strategy pivot: the business is gym-management automation — one vertical,
built and sold against a real design partner gym. Digital streams
(`website-leads`, `research_synthesis`) run in parallel. Contracting,
trading, amazon_storefront, code_audit, and the broad portfolio are mothballed.
Re-derive monthly from actual numbers.

## Ground truth used for this ranking (verify before acting)

- Career: 4th-year apprentice, Period 4 complete July 2026, Red Seal IP exam
  Jan 2027 — dominant personal income line, separate from business income.
- Alberta regulatory gates (verified 2026-07-11, Safety Codes Council): Master
  Electrician requires 3 years as a certified journeyman within the previous 5,
  then the ME exam. Earliest eligibility ~Jan 2030. Contracting under Colton's
  own ticket is impossible before then; lead generation requires no license.
- Gym vertical: pre-product. Design partner identified (acquaintance scaling
  her gym), open to being first customer. No code written; `gym_management`
  project is `workspace_only` skeleton, no agent registered.
- Website-leads: mid-validation with a real warm lead in motion. Independent of
  gym niche. Validation bar: 5 calls, ≥1 yes to a free demo.
- Research_synthesis: Chinook Brief pre-revenue (86 Payhip views, 0 sales).
  Starter Kit ready to ship. Exam-generator infra exists.
- Trading: paper only. 2 trades, both $0 PnL; no-signal counter 84+.
  Mothballed for active development; §2 gate in global.md unchanged.
- Amazon storefront: one research run, nothing listed; gate was 2026-07-18.
  Mothballed.
- Code audit, cto_new, leadgen_platform, micro_saas, permit_data, cashclaw,
  drafting_gigs, whale_desk, trade_consulting: all mothballed (deprecated in
  manifest). Crons for amazon_storefront.sh and code_audit.sh still fire until
  manually removed.
- Lifetime business revenue across all digital streams: $0.

---

## P1 — Build next

### 1. Red Seal exam engine (protects the personal income line)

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

### 2. Gym vertical — wedge product discovery and build

The critical path. One vertical, built against a real design partner gym.

- [ ] Talk to the design partner about her gym's sharpest operational pain
      point; that conversation decides the wedge product (member CRM/retention,
      class scheduling, billing/dunning automation, staff scheduling), not this
      document.
- [ ] Once the wedge is chosen, register `gym_management` as an active project
      (currently `workspace_only` — skeleton, no agent) and build it against her
      gym first.
- [ ] Ship the wedge to the design partner; iterate to proven traction before
      any generalization or suite expansion.
- Validation bar: design partner actively using the wedge product and confirming
      it solves the pain point. No external sales until this bar clears.

### 3. Revenue ledger per stream (measurement gap — carried over)

- [ ] Extend the finance pipeline (`workspace/accounting_and_forecast` domain,
      weekly cron `finance.pipeline`, Sun 18:30) with a per-stream P&L file —
      one row per income stream per month, manual entries acceptable at first.
- [x] Location: `/opt/data/agentic-os-root/data/finance/stream_ledger.csv`,
      columns `month,stream,revenue,cost_estimate,notes`. Include `career`,
      `gym_management`, `website_leads`, `research_synthesis` as streams from
      day one.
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
      Matters: Priya's tooling feeds the gym vertical's market intel if needed.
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
- [ ] **Gym wedge, 2026-09-30:** design partner actively using wedge product or
      written post-mortem and re-decision.
- [ ] **Website-leads, 2026-09-30:** 5 calls completed, ≥1 yes to free demo or
      written post-mortem and re-decision.

---

## Backburner (deliberate, not neglect)

- **Mercurial dashboard** — complete 2026-07-04. Observability, not income.
- **Martial arts wiki / BJJ course** — revisit only when a stream produces
  revenue and frees attention.
- **Petty cash / strategies pipeline** — superseded; do not start new sessions.
- **USB boot blockers** — ops chore, zero wealth impact.
- **Contracting lead engine** — mothballed per 2026-08-15 scope cut. Phase 1
      artifacts (`data/sales/markets/contracting_ev_chargers_brief.md`,
      `workspace/contracting/`) preserved but no active work.
- **Trading engine development** — mothballed. Paper-only automation already
      unscheduled; §2 gate unchanged.

## Do not touch (working, high value)

- Career agents (Jordan/Priya/Marcus/Dana/Sam) — highest ROI per token; Red
  Seal sprint is the personal income critical path.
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