# Contracting Lead Engine — Design

**Date:** 2026-07-16
**Status:** Approved in brainstorming session; implements P1 #2 of `docs/TODO.md` (human-locked portfolio ranking, 2026-07-11)
**Strategy:** Hybrid — lead generation as the wedge, trades-admin tooling as later upsell to the same contractor clients.

## Purpose

A two-sided value loop for the Edmonton electrical-services market: manufacture lead inventory (homeowner jobs in one niche) and sell it to contractor clients (per-lead or retainer). Legal today (no electrical license required for lead generation), monetizes existing OS capabilities (scraping, search, content, automation), and becomes the order book for Colton's own contracting shop (~2030).

**Validation bar (from locked TODO):** one contractor paying per-lead or on retainer by 2026-09-30, else a written post-mortem and re-decision.

**Constraints (global policy):** no spend and no external publishing/contact without Colton's approval; all network via Ren; all inference via Hermes `:free` models; all prose through /stop-slop.

## Phases

| Phase | What | Gate |
|---|---|---|
| 0 | Niche scan via existing sales Scout (unmodified) across 5 candidates: EV chargers, panel upgrades, aluminum-wiring remediation, hot tubs, suite conversions. Steered by adding contracting lead-gen to `workspace/sales/capabilities.md` (non-PROTECTED edit). Output: market brief with signal volume, competitor coverage (Google LSA, HomeStars, local SEO), per-lead economics. | Colton ratifies niche |
| 1 | Create `workspace/contracting/`; daily scraping loop + weekly contractor prospecting; Telegram approval digest | First contractor conversation |
| 1.5 | Parallel: static landing page + intake form, free hosting, no spend. Intake feeds same pipeline (exclusive, high-intent leads) | Colton approves before publish |
| 2 | Delivery-to-contracted-client through SecOps gate → first active Tier A pre-approved action (closed loop) | SecOps gate verdict + agreement in place |

**Decision (rejected alternative):** retasking the existing sales division was analyzed and rejected. The homeowner-lead side requires PII storage that the sales SOUL's PROTECTED boundary forbids; the sales loop's weekly/biweekly cadence mismatches daily signal scraping; and the hybrid strategy accumulates delivery assets that need their own workspace regardless. Reuse is targeted instead: Scout runs Phase 0 as-is; Prospector's scoring and Priya's scraping serve as code reference, not shared runtime.

## Workspace layout

```
workspace/contracting/
  SOUL.md  GOALS.md  PROJECT.yaml        # multi-agent variant, per docs/PROJECT_TEMPLATE.yaml
  agents/
    scanner/     # "Nadia" — demand-signal scraping (daily)
    dispatcher/  # "Theo"  — qualify, package, deliver (daily, approval-gated)
    rainmaker/   # "Grace" — contractor prospecting + outreach drafts (weekly)
  schemas/
    job_lead.json
    client.json
  scripts/           # invoke.sh per agent + shared lib; source system/scripts/lib/common.sh
data/contracting/
  signals/  job_leads/  clients/  outreach/  deliveries/
```

Created only after Phase 0 ratification (per TODO: "not before").

## Agents (authority: advisory; personas per OS convention)

- **Nadia (contracting.scanner)** — daily. Queries public demand signals in the chosen niche (Kijiji services-wanted, Reddit r/Edmonton and area subs, permit/classified sources) via Ren/Firecrawl only. Writes raw signals to `data/contracting/signals/`. Stores source URL + public handle only — never scrapes personal contact info. Patterns referenced from Priya's career_market_search tooling.
- **Theo (contracting.dispatcher)** — daily, chained after Nadia. Dedupes (normalized source + summary-hash + area), scores, promotes signals to `job_lead.json` records, drafts contractor-facing lead packages, assembles the Telegram approval digest. Owns delivery logging.
- **Grace (contracting.rainmaker)** — weekly (Mondays). Maintains contractor prospect list (public business info), scores niche fit (Prospector scoring pattern as reference), drafts personalized outreach for approval, tracks `pipeline_stage` per prospect.

## Data model

**`job_lead.json`** — sellable inventory:
`id`, `niche`, `source` (signal URL | intake), `status` (`raw → qualified → packaged → delivered → closed | expired`), `job_summary`, `location_area` (neighborhood granularity only at scrape time), `urgency`, `contact` (empty for scraped leads; populated only via intake-form submission), `delivered_to` (client id), `expiry` (48h default for scraped signals).

**`client.json`** — contractor prospects/clients:
`id`, `company`, `niche_fit`, public contact info, `pipeline_stage` (`prospect → contacted → conversation → agreement → active → churned`), `pricing_model` (per_lead | retainer), `delivery_preferences`, `outreach_history` (refs to approved sends only).

**PII rules (structural):**
1. Scraping never captures personal contact info — public handles/URLs only.
2. Intake submissions are the only PII source; `data/contracting/job_leads/` is **gitignored from day one** (no homeowner data in git history — also protects the future public-repo plan).
3. Delivered leads carry contact info to exactly one client; every delivery logged in `deliveries/`.

## Loop mechanics — proposed Vera rules

Staged here; added to `system/vera/rules.yaml` only during approved implementation.

1. `contracting_scan` — daily 07:00 MT (America/Edmonton), triggers Nadia. `max_daily_triggers: 1`.
2. `contracting_qualify` — `state_age` chain off Nadia's completion (same pattern as `sales_lead_gen`), triggers Theo.
3. `contracting_rainmaker` — weekly Monday window after fresh scan, triggers Grace.
4. `contracting_silent_failure` — flag if `data/contracting/signals/` unwritten >48h; surfaces in health report. Ships with the loop, not after.

## Approval channel

**Policy amendment required (one line, human-approved via this spec):** `contracting.dispatcher` may send approval digests via Telegram **to Colton only** — the second Telegram exception alongside `system.daily_brief`.

- Digest ~08:00 MT: new lead packages, Grace's pending outreach drafts.
- Colton replies in Telegram ("approve 1,3", "hold 2", "edit 4: …"). Nothing external moves without a reply; unapproved scraped leads expire on their 48h clock.
- Approvals logged with timestamps in `data/contracting/outreach/` — this log is the evidence base for Phase 2's Tier A case.
- Telegram send failure → fallback to bus board inbox + loud log entry. Never auto-proceeds.

**Phase 2 graduation:** at `pipeline_stage: agreement`, delivery-to-that-client goes to the SecOps gate as a Tier A request: fixed recipient, fixed template, capped frequency. On approval, Theo delivers to that paying client autonomously; deliveries appear in the daily brief after the fact. New-prospect outreach remains human-approved indefinitely.

## Error handling

- All scripts source `common.sh`; structured logs to `system/logs/contracting.log`; non-zero exit on failure (Vera `log_failure` + health report visibility for free).
- Ren failure / empty scrape: clean exit with logged warning; Theo skips empty sets.
- Source markup drift: per-source minimum-fields parse check; zero parseable signals for 3 consecutive days → flagged in digest.
- Dedupe before packaging (duplicate delivery to a client is a refund conversation).
- Approval-channel failure handled as above.

## Testing

- Unit: jsonschema validation for both schemas; Theo scoring/dedupe/expiry against fixture signals.
- Scraper parsing against saved HTML fixtures only — deterministic, no live-site or Ren dependency in tests.
- E2E dry run: fixtures → parse → qualify → digest rendered to file (not sent) → mock approval → delivery record. Single command, greppable output.

## Acceptance (GOALS.md "done when")

1. Niche brief written (`data/sales/markets/`) and niche ratified by Colton.
2. Loop runs 7 consecutive days with structured logs, zero silent failures.
3. ≥10 qualified leads/week in the chosen niche.
4. First outreach approved and sent.
5. One paying contractor by 2026-09-30 — else written post-mortem per TODO gate.

## Ledger tie-in

`contracting_leads` stream row in `data/finance/stream_ledger.csv` from first revenue (per TODO P1 #3).
