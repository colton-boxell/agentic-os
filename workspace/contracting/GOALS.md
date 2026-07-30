# GOALS — Contracting Lead Engine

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
