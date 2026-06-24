# Trading — Long-Term Memory

*Compiled: 2026-06-24 | Source: quant/risk/scanner/intel MEMORY.md + LEARNINGS.md*

---

## System Identity

**Agent:** trading.counsel  
**Mode:** Paper trading only (Alpaca Paper API)  
**Authority:** Autonomous paper only — live migration requires 6+ months positive Sharpe + human approval  
**Cycle:** Every 5 minutes, 07:00–13:00 MT Mon–Fri; close cycle at 14:05 MT  

---

## Capital State (as of 2026-06-14)

| Item | Value |
|---|---|
| Starting capital | $20,000 (paper) |
| Current capital | $20,000 (no trades executed) |
| Drawdown hard stop | 15% ($17,000) |
| Capital floor | $15,000 |
| Total trades executed | 0 |

---

## Pair Universe

**Last scan:** 2026-06-14 | **Lookback:** 500 days | **Universe:** 29/30 symbols (HRL dropped — incomplete Alpaca data)  
**Discovered pairs:** 15 (max 2/sector, 8 sectors)

Top pairs by p-value:

| Pair | Sector | Scanner p-value | Half-Life |
|---|---|---|---|
| MRK/AMGN | Healthcare | 0.000144 | 7.2d |
| GIS/MKC | Consumer Staples | 0.000166 | 9.1d |
| DUK/PPL | Utilities | 0.000204 | 6.0d |
| WFC/AXP | Financials | 0.000521 | 6.9d |
| SRE/XEL | Utilities | 0.000562 | 8.5d |

---

## Known Issues (Active)

1. **Lookback mismatch** — Scanner uses 500-day window; strategy validates at 60 days. Most discovered pairs fail live 60-day cointegration (p>0.4). Only `HON/MMM` from DEFAULT_PAIRS fully qualifies in current regime. Fix: re-run scanner at 90-day lookback. Status: Proposed (1/3 instances for SOUL.md integration).

2. **HRL consistently drops** — Incomplete Alpaca data for Hormel. Replace with HSY or SJM in ConsumerStaples universe.

3. **DUK/PPL and SRE/XEL half-life below threshold** — Both pass p<0.05 at 60 days but half-life ~1.5d fails MIN_HALF_LIFE=2. Watch vs. raise threshold.

4. **performance.py not in run loop** — Script exists but not called from strategy.py. Must be wired into exit logic to log trade outcomes. `performance_log.csv` does not yet exist.

---

## State Files

All state files live in `/opt/data/agentic-os-root/data/trading/`:
- `discovered_pairs.json` — scanner output (15 pairs)
- `pairs_state.json` — live z-score state per pair
- `portfolio_state.json` — open positions
- `cointegrated_pairs.csv` — full scanner results (77 pairs pre-filter)

---

## Next Milestones

- Re-run scanner at 90-day lookback
- Replace HRL with HSY or SJM
- Wire performance.py into exit logic after first trade
- First performance report after 10 trades
- 6-month Sharpe review gate before any live capital discussion
