# Risk Engine — Lessons

*Distilled from LEARNINGS.md. Each entry here has been confirmed and represents standing knowledge for this agent.*

---

## Hard Stops

**The hard stop is a kill switch, not a negotiation.**
DRAWDOWN_HARD_STOP at 15% blocks all new entries the moment it fires. The Quant Engine has no authority to override it. The only path back to trading after a hard stop is human review and manual reset.

**Paper loss counts toward drawdown.**
Unrealized P&L on open positions is included in the drawdown calculation. A position sitting at −$800 unrealized is a real drawdown event. Ignoring open positions overstates available capital and delays the hard stop.

---

## Performance Metrics

**Metrics are meaningless before 10 trades.**
Rolling Sharpe, win rate, and profit factor require sample size. Report the numbers but do not act on them — no parameter changes, no strategy adjustments — until at least 10 closed trades are logged.

**performance.py must be called on every trade exit.**
The Risk Engine is blind without the trade log. As of 2026-06-14, `log_trade()` is wired into strategy.py exit logic. P&L is placeholder (0.0) until cost basis tracking is added. Verify this integration is intact before assuming the risk engine has data.

---

## System Health

**File freshness is a health signal.**
Stale `discovered_pairs.json` (>7 days), stale `sentiment_state.json` (>15 minutes during market hours), or missing `performance_log.csv` are system health failures, not normal operating states. Report them.

**The system that doesn't trade can't blow up.**
When system health is uncertain — stale files, missing logs, unexpected portfolio state — the correct action is to halt new entries and surface the anomaly for human review.

---

## Live Capital Gate

**Six months of positive rolling Sharpe on paper is the minimum gate for live deployment.**
This constraint cannot be overridden by any agent. It is set at the project SOUL level. The Risk Engine enforces it; it does not interpret it.
