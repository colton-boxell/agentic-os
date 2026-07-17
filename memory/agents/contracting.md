# contracting — consolidated agent memory

## Facts
- Niche: ev_chargers ("EV charger installs"), ratified by Colton 2026-07-16 from market brief data/sales/markets/market_brief_2026-07-16.json.
- Chinook/Scout research provenance: Ren reply re-scout-niche-1784191423 (8 live web sources); Hermes structuring bypassed due to non-JSON output.
- Validation gate: one paying contractor by 2026-09-30 (docs/TODO.md P1 #2), else post-mortem.
- Approval channel: Telegram digest from contracting.dispatcher (policy exception 2026-07-16).

## Learnings
(none yet — first entries after the 7-day soak)

## Follow-ups (first week, from final review 2026-07-17)
- state_age chain key contracting_scan_last never lands in vera_state (orchestrator doesn't read the scanner's state file) — qualify fires throttle-gated, not scan-sequenced. Same latent gap in sales_lead_gen. Fix: write key into state.json or switch rule to data_stale.
- qualify.py expire_leads never rewrites prior-day leads_*.json — stale leads in old files keep status "qualified". Matters as history accumulates.
