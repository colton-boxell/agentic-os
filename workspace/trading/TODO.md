Build a Polymarket/Kalshi discrepancy arbitrage strategy inside /opt/data/agentic-os-root/workspace/trading/.

Directory Structure to Create:
/opt/data/agentic-os-root/workspace/trading/
├── strategies/
│   └── prediction_market/
│       ├── __init__.py
│       ├── scanner.py           # Polymarket + Kalshi price fetchers
│       ├── discrepancy.py       # Core arb detection & sizing logic
│       ├── execution.py         # Order routing (paper mode first)
│       ├── risk.py              # Position limits, exposure caps, kill switches
│       ├── models.py            # Pydantic models for markets, orders, positions
│       └── config.yaml          # Venue APIs, thresholds, limits
├── data/
│   └── prediction_market/       # Created at runtime
└── tests/
    └── test_prediction_market.py

Scanner (scanner.py):
- Polymarket: Use CLOB REST API (https://clob.polymarket.com) — public endpoints, no auth for reading
- Kalshi: Use HTTP API (https://api.elections.kalshi.com/trade-api/v2) — requires API key from .env
- Fetch: all open markets, bid/ask, volume, open interest, expiration
- Normalize to common schema: MarketSnapshot(venue, market_id, question, yes_bid, yes_ask, no_bid, no_ask, volume, oi, expiry_ts)
- Rate limit: respect each venue's limits (Polymarket ~10 req/s, Kalshi ~5 req/s)
- Cache responses for cycle duration (5 min)

Discrepancy Logic (discrepancy.py):
- Match markets by semantic equivalence (same event, same outcome) — use fuzzy string matching on question text + date parsing
- Compute: spread = abs(poly_yes_bid - kalshi_yes_ask) and vice versa
- Filter: min spread threshold (config), min liquidity (volume + OI), max time to expiry
- Output: ArbOpportunity(market_pair, spread_bps, max_size, expected_edge, confidence)
- Kelly sizing with fractional Kelly (configurable, default 0.25)

Execution (execution.py):
- Paper mode only (live trading gated by human + Vera approval)
- Simulate fills at bid/ask with slippage model
- Track: PaperPosition(market_id, venue, side, size, entry_price, timestamp)
- PnL marking: mid-price mark-to-market each cycle
- Output fills to data/trading/prediction_market/fills_YYYYMMDD.jsonl

Risk (risk.py):
- Max gross exposure per venue (config)
- Max net exposure per event (config)
- Max single-market position (config)
- Kill switch: daily loss limit, venue API failure count
- Output risk metrics to data/trading/prediction_market/risk_YYYYMMDD.json

Config (config.yaml):
venues:
  polymarket:
    base_url: "https://clob.polymarket.com"
    rate_limit_rps: 10
  kalshi:
    base_url: "https://api.elections.kalshi.com/trade-api/v2"
    rate_limit_rps: 5
    api_key_env: "KALSHI_API_KEY"
    api_secret_env: "KALSHI_API_SECRET"

thresholds:
  min_spread_bps: 50
  min_volume_24h: 1000
  min_open_interest: 500
  max_hours_to_expiry: 168

risk:
  max_gross_exposure_usd: 5000
  max_net_exposure_per_event_usd: 2000
  max_single_market_usd: 500
  daily_loss_limit_usd: 1000
  fractional_kelly: 0.25

execution:
  mode: "paper"
  slippage_bps: 10

Environment Variables (add to /opt/data/.env):
KALSHI_API_KEY=...
KALSHI_API_SECRET=...

Tests:
- Unit tests for: market matching, spread calc, Kelly sizing, risk limits
- Integration test: full cycle with mocked API responses
- Use pytest, fixtures in tests/conftest.py

Code Style:
- Type hints everywhere (Python 3.11+)
- Pydantic v2 for all data models
- Structured logging (json format)
- No global state — pass config explicitly
- Async for API calls (httpx.AsyncClient)

Integration:
- Agent: trading.counsel (registered in agentic-os-root)
- Schedule: */5 07–13 Mon–Fri via run_cycle.sh
- Data writes: agentic-os-root/data/trading/prediction_market/
- Logs: agentic-os-root/system/logs/trading.log
- Vera monitors via logs & data freshness

Notes:
- API keys: Add KALSHI_API_KEY / KALSHI_API_SECRET to /opt/data/.env
- Market matching is the hardest part — consider manual mapping table for known equivalent markets
- Paper mode only — live execution requires explicit human + Vera approval
