# Strategies Engine — Current Memory

*As of: 2026-06-27 | Stage: Agent initialized; pipeline seeded with two known strategies*

---

## Active Strategies (Running)

| Strategy | Agent | Venue | Status | Started |
|---|---|---|---|---|
| Equity Stat Arb (pairs) | Quant Engine | Alpaca Paper | Paper — warm-up, no trades | 2026-06-14 |
| Prediction Market Arb | `prediction_market/` | Polymarket / Kalshi | Built, paper mode | 2026-06-14 |

---

## Strategy Pipeline

| Slug | Type | Feasibility Score | Status | Notes |
|---|---|---|---|---|
| `equity_stat_arb` | Statistical arbitrage | — | live/paper | Current system — Quant Engine |
| `prediction_market_arb` | Risk arbitrage | — | paper | Cross-venue Polymarket/Kalshi discrepancy |
| `crypto_funding_rate` | Statistical / carry | TBD | discovered | Perp vs spot funding rate on Binance/Bybit/Kraken |
| `forex_triangular_arb` | Pure arbitrage | TBD | discovered | Triangular FX discrepancy on spot markets |
| `options_vol_arb` | Statistical arbitrage | TBD | discovered | IV vs realized vol; delta-neutral positioning |
| `futures_roll_yield` | Carry / momentum | TBD | discovered | Contango backwardation in commodities/equity futures |
| `crypto_dex_arb` | Pure arbitrage | TBD | discovered | Cross-DEX and DEX/CEX price discrepancy |

*All pipeline entries at `discovered` status are candidates for deep-research evaluation. No briefs written yet.*

---

## Prediction Market Module

**Location:** `strategies/prediction_market/`

| Component | File | Function |
|---|---|---|
| Scanner | `scanner.py` | Fetches markets from Polymarket + Kalshi; finds equivalent events |
| Discrepancy detector | `discrepancy.py` | Identifies spread > `min_spread_bps` (default 50bps) |
| Execution simulator | `execution.py` | Paper fills with slippage; fractional Kelly sizing |
| Risk enforcer | `risk.py` | Max gross exposure $5,000; max per-event $2,000; daily loss limit $1,000 |
| Config | `config.yaml` | Rate limits, thresholds, Kelly fraction (0.25), slippage (10bps) |

**API keys needed:** `KALSHI_API_KEY` and `KALSHI_API_SECRET` in `/opt/data/.env`. Polymarket endpoints are public.
**Output:** `data/prediction_market/` (not yet wired into agentic-os data domain).

---

## Research Sessions Log

| Date | Domain | Candidates Found | Top Result | Status |
|---|---|---|---|---|
| — | — | — | — | No sessions yet |

---

## Known Gaps

1. **Pipeline has no evaluated briefs yet.** Six candidate strategies are at `discovered` status. First research session should target `crypto_funding_rate` — highest feasibility estimate, retail-accessible, well-documented.
2. **`prediction_market/` is not wired to agentic-os data domain.** Output goes to `data/prediction_market/` locally but there is no `data_domains` entry in manifest for it. Add when first real data is generated.
3. **`strategies/pipeline/` directory does not exist yet.** Create it and `pipeline.json` on first research session output.

---

## Next Actions

- [ ] Invoke `/deep-research` on `crypto_funding_rate` — highest-feasibility candidate, clear edge mechanism, venue-accessible (Kraken futures available)
- [ ] Invoke `/deep-research` on `forex_triangular_arb` — pure arbitrage, no directional risk, good fit for the system's arb-first philosophy
- [ ] Invoke `/deep-research` on `options_vol_arb` — options chain access via Alpaca; natural complement to existing equity infrastructure
- [ ] Create `strategies/pipeline/` directory and `pipeline.json` schema
- [ ] Wire `prediction_market/` output to agentic-os data domain
