
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Ticker extraction iterates all tickers/aliases per text O(n*m) instead of using compiled regex or trie for O(n) lookup.
- Redundant lowercasing for aliases but not bare tickers creates inconsistent case handling.
- No unit tests for ticker extraction edge cases (single-letter, case variations, alias collisions).

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Writes discovered_pairs.json atomically but strategy reads without version/checksum validation
- Duplicate quantitative logic with strategy.py and backtest.py (hedge ratio, cointegration)

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Writes discovered_pairs.json atomically but strategy reads it without version or checksum validation
- Duplicate quantitative logic for hedge ratio and cointegration with strategy.py and backtest.py

## [Vera — 2026-08-05 | Source: code_audit.cass]
- Writes discovered_pairs.json atomically but strategy reads it without version or checksum validation risking stale data
- Shares duplicate quantitative logic with strategy.py and backtest.py creating maintenance burden and drift risk
