
## [Vera — 2026-06-30 | Source: code_audit.cass]
- ArbOpportunity dataclass missing max_size, market_a_snapshot, market_b_snapshot fields
- MarketSnapshot model fields inconsistent with mark_to_market usage (bid/ask vs yes_bid/yes_ask)
- Fill NamedTuple serialization uses non-existent model_dump_json() method
