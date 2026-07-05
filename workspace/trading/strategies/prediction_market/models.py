"""
Pydantic v2 data models for Polymarket/Kalshi arbitrage strategy.
"""

from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class MarketSnapshot(BaseModel):
    """Point-in-time snapshot of a prediction market.

    Represents a single market's current state (prices, volume, open interest)
    at a specific venue and timestamp.
    """
    model_config = ConfigDict(frozen=True)

    venue: str = Field(..., description="Venue identifier (e.g., 'polymarket', 'kalshi')")
    market_id: str = Field(..., description="Unique market identifier at venue")
    question: str = Field(..., description="Market question or description")
    yes_bid: float = Field(..., description="Current bid price for YES outcome")
    yes_ask: float = Field(..., description="Current ask price for YES outcome")
    no_bid: float = Field(..., description="Current bid price for NO outcome")
    no_ask: float = Field(..., description="Current ask price for NO outcome")
    volume: float = Field(..., description="24h trading volume in USD")
    oi: float = Field(..., description="Open interest in USD")
    expiry_ts: int = Field(..., description="Unix timestamp of market expiration")


class ArbOpportunity(BaseModel):
    """An identified arbitrage opportunity across two markets.

    Represents a price discrepancy between two venues/markets covering
    the same event, with estimated edge and risk metrics.
    """
    model_config = ConfigDict(frozen=True)

    market_pair: tuple[MarketSnapshot, MarketSnapshot] = Field(
        ...,
        description="Pair of market snapshots representing the arb opportunity"
    )
    spread_bps: float = Field(..., description="Spread width in basis points")
    max_size: float = Field(..., description="Maximum position size (USD) to capture arb")
    expected_edge: float = Field(..., description="Expected profit (USD) after costs")
    confidence: float = Field(..., description="Confidence score (0.0-1.0)")


class PaperPosition(BaseModel):
    """A position held in paper (simulation) trading mode.

    Records a single leg of a position for tracking in backtests or paper trading.
    """
    model_config = ConfigDict(frozen=True)

    market_id: str = Field(..., description="Market identifier")
    venue: str = Field(..., description="Venue identifier")
    side: str = Field(..., description="Position side (YES or NO)")
    size: float = Field(..., description="Position size in USD")
    entry_price: float = Field(..., description="Entry price (0.0-1.0)")
    timestamp: datetime = Field(..., description="Time position was opened")


class Fill(BaseModel):
    """Execution record for an order fill.

    Records the execution details of a buy or sell order, including
    slippage and timestamps for reconciliation.
    """
    model_config = ConfigDict(frozen=True)

    opportunity_id: str = Field(..., description="ID of the opportunity this fill is part of")
    venue: str = Field(..., description="Venue where order was executed")
    market_id: str = Field(..., description="Market identifier")
    side: str = Field(..., description="Order side (BUY or SELL)")
    size: float = Field(..., description="Filled size in USD")
    price: float = Field(..., description="Execution price (0.0-1.0)")
    timestamp: datetime = Field(..., description="Execution timestamp (UTC)")
    slippage_bps: float = Field(..., description="Slippage in basis points")


class RiskMetrics(BaseModel):
    """Aggregated risk and performance metrics.

    Tracks gross/net exposure, daily P&L, API health, and kill-switch state
    for risk monitoring and reporting.
    """
    model_config = ConfigDict(frozen=True)

    gross_exposure_usd: float = Field(..., description="Sum of absolute position sizes (USD)")
    net_exposure_per_event: dict[str, float] = Field(
        ...,
        description="Net exposure by event identifier (USD)"
    )
    daily_pnl: float = Field(..., description="Daily profit/loss (USD)")
    api_failure_counts: dict[str, int] = Field(
        ...,
        description="Failure count by venue (e.g., {'polymarket': 2, 'kalshi': 0})"
    )
    kill_switch_triggered: bool = Field(..., description="Whether risk kill-switch is active")
