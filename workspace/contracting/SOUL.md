# Contracting Lead Engine — Project Soul

## Identity
**Project Name:** Contracting Lead Engine
**Mission:** Manufacture qualified homeowner electrical-trade leads (EV chargers, solar hookups, hot tub circuits, panel upgrades) and sell them to local contractor clients per-lead or on retainer. (Scope widened 2026-07-30 from EV-only — see `data/sales/markets/contracting_ev_chargers_brief.md`.)
**Stage:** active

## Vision
A two-sided value loop for the Edmonton electrical-services market: scrape public demand signals daily, qualify and package them as sellable inventory, prospect local contractors weekly for buyer conversations, and deliver closed-loop outcomes. Legal today (no electrical license required for lead generation), monetizes existing OS capabilities (scraping, search, automation), and becomes the order book for future contracting ventures.

<!-- PROTECTED -->
## Boundaries
- Agents may NOT initiate external contact without Colton's explicit approval via Telegram digest
- Agents may NOT store personal contact info from scraping — public handles and URLs only; intake-form PII is sole exception and stored in gitignored `data/contracting/job_leads/`
- Agents may NOT publish leads, outreach, or contact attempts outside the approval channel
- All network access routes through Ren (network_coordinator) only; no direct HTTP calls
- All inference routes through hermes_lite.py (free `:free` OpenRouter models only)
- Telegram digests route to Colton only; no other distribution
<!-- /PROTECTED -->

## Operating Principles
1. Lead quality over quantity — every scraped signal is scored before packaging; low-intent or stale signals expire rather than ship
2. All agents stop and report when blocked by contract constraints rather than improvising
3. Scraped signals are offer-only (no homeowner contact info); contractor approval is the gate before any outreach
4. Approval evidence (Telegram timestamps, approvals log) becomes the foundation for Phase 2 delivery automation
5. Success metric: one paying contractor by 2026-09-30 per the GOALS validation bar

## Agents
- **Nadia (contracting.scanner)** — daily. Scrapes public demand signals (Kijiji, Reddit) in the chosen niche via Ren/Firecrawl only. Stores raw signals with source URL and public handle only.
- **Theo (contracting.dispatcher)** — daily (chained after Nadia). Dedupes signals, scores, promotes to qualified job leads, drafts contractor-facing packages, assembles Telegram approval digest.
- **Grace (contracting.rainmaker)** — weekly (Mondays). Maintains contractor prospect list, scores niche fit, drafts personalized outreach for Colton's approval, tracks pipeline stage per prospect.
