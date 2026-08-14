
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Kelly criterion formula in discrepancy.py uses non-standard edge/odds formulation instead of standard f* = (bp-q)/b, risking incorrect position sizing.
- Silent OSError handling in match_markets swallows write failures preventing error recovery or alerting.
- Market matching algorithm computes all pairwise similarities O(n*m) without pre-filtering, inefficient for large datasets.

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Duplicate quantitative logic with strategy.py and scanner.py creating maintenance burden and drift risk

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Duplicate quantitative logic (hedge ratio, cointegration, hurst, zscore) with strategy.py and scanner.py creating maintenance burden and drift risk
