# Quant Engine — Lessons

*Distilled from LEARNINGS.md. Each entry here has been confirmed and represents standing knowledge for this agent.*

---

## Strategy & Parameters

**Lookback window is a regime choice, not a fixed setting.**
The scanner runs at 500 days to find structural pairs. The strategy validates at 60 days to confirm current-regime cointegration. These two windows serve different purposes and will naturally disagree — most scanner pairs will not pass live 60-day validation. This is expected, not a bug. The 60-day window is the authoritative gate for live trading.

**Z-score buffer requires 50 minutes of warm-up.**
The spread history needs 10 live ticks before z-scores are meaningful. Any cycle reporting z=0.00 on all pairs in the first hour is behaving correctly. Do not tune parameters to force early signals.

**Backtest Sharpe is directional, not predictive.**
The backtest uses daily yfinance data and a simple z-score; live trading uses 5-minute ticks with real slippage. Treat a backtest Sharpe of 1.5 as "this pair has some edge," not "expect 1.5 Sharpe live."

---

## Execution

**Market orders are acceptable on paper — not on live capital.**
Current fire-and-forget market order logic is appropriate for paper trading at $2,500/leg. On live capital, limit orders with slippage controls are required before deployment.

**Equity curve uses mark-to-market while in position.**
Capital value during an open position = starting capital + unrealized P&L at entry prices. Slippage deducts at both entry and exit. Do not double-count slippage.

---

## Signals

**HON/MMM has been the only fully qualifying pair in the 60-day window (as of 2026-06-14).**
It passes both p<0.05 and MIN_HALF_LIFE=2d. All other scanner pairs fail the live cointegration gate. A 90-day scanner rescan is the most likely fix for pair scarcity — see OBS-001 in LEARNINGS.md.

---

## Integration

**Auto-rescan fires when `discovered_pairs.json` is ≥7 days old.**
The strategy detects freshness at the top of each cycle. The scanner is launched as a background subprocess — the strategy continues on current pairs while it runs. Do not block the main loop waiting for scanner output.

**Sentiment is called every cycle, not once on startup.**
`intel/news_sentiment.py` refreshes `sentiment_state.json` at the top of each 5-minute cycle. The veto check must happen after the refresh, not before.
