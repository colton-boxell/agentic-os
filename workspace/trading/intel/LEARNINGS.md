
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Case-sensitive bare ticker matching in news_sentiment.py misses lowercase mentions (e.g., 'jpm' for 'JPM').
- Single-letter tickers like 'C' produce false positives matching common words via word-boundary regex.
- Silent exception handling in _active_tickers hides portfolio_state.json and discovered_pairs.json read failures.

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Schema drift between news_sentiment.py and sentiment.py VADER daemon corrupts sentiment_state.json silently
- Hardcoded LOOKBACK_HOURS=4 in news_sentiment.py not configurable via environment

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Schema drift between news_sentiment.py and VADER daemon sentiment_state.json formats causes silent data corruption in strategy
- Hardcoded LOOKBACK_HOURS=4 in news_sentiment.py not configurable via environment variable
- VADER daemon writes incompatible schema missing source and generated_at fields that strategy._sentiment() expects

## [Vera — 2026-08-05 | Source: code_audit.cass]
- Schema drift between news_sentiment.py and VADER sentiment.py writes incompatible sentiment_state.json formats silently corrupting strategy input
- Hardcoded LOOKBACK_HOURS=4 in news_sentiment.py is not configurable via environment
- Recompiles regex on every import in news_sentiment.py adding unnecessary startup overhead
