# Risk Engine — Current Memory

*As of: 2026-06-27 | Stage: Paper trading, warm-up phase, no trades executed*

---

## Capital State

| Item | Value |
|---|---|
| Starting capital | $20,000 (paper) |
| Current capital | $20,000 (no trades executed yet) |
| Peak capital | $20,000 |
| Current drawdown | 0.0% |
| Drawdown hard stop | 15% ($17,000) |
| Capital floor | $15,000 |

---

## Trade History

| Metric | Value |
|---|---|
| Total trades | 0 |
| Winning trades | — |
| Win rate | — |
| Rolling Sharpe (20T) | — |
| Profit factor | — |

No trades have been executed. System has been running signal generation continuously since 2026-06-14 but z-scores on available pairs have not crossed the Z_ENTRY=2.0 threshold.

---

## System Health

| File | Status | Age |
|---|---|---|
| `pairs_state.json` | No entries yet | — |
| `portfolio_state.json` | No positions | Current |
| `discovered_pairs.json` | 15 pairs | 2026-06-14 |
| `sentiment_state.json` | All 0.0 (neutral) | Current |
| `performance_log.csv` | Does not exist | — |

---

## Known Issues

1. **No trades yet** — Z-scores on all pairs are below 2.0 entry threshold. This is expected during warm-up while the 60-day lookback window populates with live data.
2. **performance.py not integrated into run loop** — The script exists but is not called from strategy.py. It will need to be invoked post-trade to log outcomes.
3. **performance_log.csv schema not initialized** — File does not exist; will be created on first trade.

---

## Next Actions

- [ ] Integrate performance.py call into strategy.py exit logic to log trade outcomes
- [ ] Initialize `performance_log.csv` with header row on first run
- [ ] Add drawdown check to strategy.py `run_cycle()` — halt entries if drawdown ≥ 15%
- [ ] Write first performance report after 10 trades
