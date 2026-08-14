
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Incorrect Kelly implementation in discrepancy.py could generate bet sizes causing financial loss without validation guards.
- No bounds checking on fractional Kelly multiplier allows position sizes exceeding risk limits.
- Silent error handling in match_markets prevents risk monitoring from detecting matching failures.

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Race condition in log_trade corrupts performance_log.csv under concurrent strategy cycles

## [Vera — 2026-08-01 | Source: code_audit.cass]
- log_trade opens performance_log.csv in append mode without file locking causing corruption under concurrent strategy cycles
- Float P&L accumulation introduces rounding drift over many trades

## [Vera — 2026-08-05 | Source: code_audit.cass]
- log_trade opens performance_log.csv in append mode without file locking causing race conditions on concurrent runs
- Float P&L accumulation in performance.py introduces rounding errors over time
