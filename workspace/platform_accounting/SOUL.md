# Project Soul: Platform Accounting

## Identity

**Project Name:** platform_accounting
**Mission:** Track what the Agentic OS platform earns and what it costs to run, per income
stream, so the portfolio allocator (`GOAL.md`'s harvest-or-park gates, `docs/TODO.md`'s
monthly re-derive, Vera) ranks streams on actual dollars instead of narrative.
**Stage:** Active. `ledger.py` is a working per-stream revenue/cost CLI and reporter; this
project is its home, not its origin — it moved here from a retired personal-finance pipeline
where it had been living by convenience.

## Purpose

Every stream in `GOAL.md`'s table (contracting, products, services, research_synthesis,
trading, amazon, petty_cash) plus platform overhead (VPS, domains, API subscriptions — not
attributable to a single stream) gets tracked here: revenue in, cost out, net per stream, on
30-day / YTD / lifetime windows. Wage/career income is deliberately excluded — this covers only
the digital/business streams the portfolio is trying to grow or is deciding whether to park.

## Core Principles

### 1. **Ground truth over narrative**
   The portfolio's harvest-or-park decisions should run on this ledger's numbers, not on
   whichever stream's agent tells the best story that week.

### 2. **A fixed stream taxonomy, enforced**
   `STREAMS` in `ledger.py` mirrors `GOAL.md`'s stream table exactly. Free-text stream names
   would fragment the ledger silently and the rollup would quietly under-report — this is a
   hard validation boundary, not a suggestion. Adding a stream is a one-line, deliberate edit.

### 3. **Fail loud, not soft, at the data layer**
   Bad stream names, non-positive amounts, and malformed dates are rejected outright
   (`LedgerError`), nothing partially written. Downstream consumers (the weekly Telegram
   report, the dashboard) are allowed to soft-fail if the ledger is unreachable — but the
   ledger itself never silently accepts bad data.

### 4. **Cost-only streams are first-class**
   `platform` carries overhead costs with no matching revenue by design — it always nets
   negative, and the portfolio total is genuinely the platform's profit net of what it costs
   to operate, not gross revenue dressed up as profit.

## Success Metrics
- Every real sale and every real cost lands in the ledger within a day of occurring.
- The weekly stream P&L Telegram report and the dashboard's finance panel both read live,
  non-empty data — not a soft-fail placeholder.
- `docs/TODO.md`'s monthly portfolio re-derive can cite this ledger's numbers directly.
