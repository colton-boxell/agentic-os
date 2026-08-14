
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Kelly formula in discrepancy.py lacks input validation for bankroll > 0 and fractional in [0,1], producing unbounded fractions.
- Position sizing caps at bankroll but does not validate Kelly fraction bounds, allowing excessive leverage.
- Edge/odds parameterization in kelly_size does not map to standard decimal-odds Kelly formulation used in quantitative finance.

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Float arithmetic in position sizing lacks Decimal precision causing silent equity drift
- Bare except blocks swallow error context preventing self-healing in strategy.py
- No input validation on financial calculations allows None/negative prices to propagate

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Float arithmetic in position sizing and hedge ratio calculations lacks Decimal precision causing silent equity drift
- Bare except Exception blocks in historical data, live prices, and cointegration swallow error context preventing self-healing
- No input validation on price series allows NaN, zero, or negative values to propagate through quantitative functions

## [Vera — 2026-08-05 | Source: code_audit.cass]
- Float arithmetic in position sizing uses native float instead of Decimal causing silent equity drift
- Bare except Exception blocks swallow error context preventing self-healing in strategy.py
- No input validation on price series allows None, negative, or NaN values to propagate through quantitative functions
