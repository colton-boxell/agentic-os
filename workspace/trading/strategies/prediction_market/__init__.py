"""
Polymarket/Kalshi prediction market arbitrage strategy.

This module implements cross-venue price discrepancy detection and paper-mode
execution for prediction market spreads. Core components:

- scanner: Fetch and normalize market data from Polymarket and Kalshi
- discrepancy: Detect and size arbitrage opportunities
- execution: Paper mode order simulation and PnL tracking
- risk: Position limits, exposure caps, kill switches
- models: Pydantic data models for markets, orders, positions

Paper mode only — live execution requires explicit human + Vera approval.
"""

__version__ = "0.1.0"

# Stub exports — will be populated as modules are implemented
__all__ = [
    "scanner",
    "discrepancy",
    "execution",
    "risk",
    "models",
]
