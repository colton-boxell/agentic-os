# Prediction Market Strategy — TODO

## Live venue (Canada)
- Research Betfair Exchange availability in your province before wiring real money
- Register for Betfair API key once eligibility confirmed
- Implement `BetfairScanner` following the same `fetch_markets` / `fetch_orderbook` interface as `ManifoldScanner`
- Swap Manifold → Betfair in `config.yaml` and `scan_all_venues`

## Manifold AMM limitation
- Current bid/ask is approximated as `probability ± amm_spread` (1%) — not a real order book
- For production, replace with a venue that has a genuine CLOB (e.g., Betfair, Polymarket itself)
- Consider using Manifold's per-trade pricing endpoint for more accurate fill estimates in the meantime
