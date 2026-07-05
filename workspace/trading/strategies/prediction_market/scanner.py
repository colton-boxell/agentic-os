"""
Polymarket and Manifold market scanner.

Concurrent fetching of markets from both prediction market venues.
Polymarket uses a CLOB REST API; Manifold uses a public REST API (no auth).
"""

import asyncio
import httpx
from typing import Optional

from .models import MarketSnapshot


class RateLimiter:
    """Token bucket rate limiter."""

    def __init__(self, rps: int) -> None:
        self.rps = rps
        self.tokens = float(rps)
        self.last_update = 0.0
        self.lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self.lock:
            now = asyncio.get_event_loop().time()
            elapsed = now - self.last_update
            self.tokens = min(self.rps, self.tokens + elapsed * self.rps)
            self.last_update = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
        await asyncio.sleep(1.0 / self.rps)
        await self.acquire()


class PolymarketScanner:
    """Polymarket CLOB market scanner."""

    def __init__(self, config: dict, client: httpx.AsyncClient) -> None:
        self.config = config
        self.client = client
        self.rate_limiter = RateLimiter(rps=config.get("rps", 10))

    async def fetch_markets(self) -> list[MarketSnapshot]:
        endpoint = f"{self.config['base_url']}/markets"
        params = {"status": "open", "limit": 500}
        await self.rate_limiter.acquire()
        try:
            resp = await self.client.get(endpoint, params=params, timeout=30.0)
        except httpx.HTTPError:
            return []
        if resp.status_code != 200:
            return []
        snapshots: list[MarketSnapshot] = []
        for m in resp.json().get("markets", []):
            try:
                snapshots.append(MarketSnapshot(
                    venue="polymarket",
                    market_id=m["id"],
                    question=m.get("question", ""),
                    yes_bid=float(m.get("yes_bid", 0.0)),
                    yes_ask=float(m.get("yes_ask", 0.0)),
                    no_bid=float(m.get("no_bid", 0.0)),
                    no_ask=float(m.get("no_ask", 0.0)),
                    volume=float(m.get("volume", 0.0)),
                    oi=float(m.get("openInterest", 0.0)),
                    expiry_ts=int(m.get("expiry", 0)),
                ))
            except (KeyError, TypeError, ValueError):
                continue
        return snapshots

    async def fetch_orderbook(self, market_id: str) -> dict:
        endpoint = f"{self.config['base_url']}/book"
        await self.rate_limiter.acquire()
        try:
            resp = await self.client.get(endpoint, params={"marketId": market_id}, timeout=30.0)
        except httpx.HTTPError:
            return {}
        return resp.json() if resp.status_code == 200 else {}


class ManifoldScanner:
    """Manifold Markets scanner.

    Manifold uses a CPMM (AMM) model — there is no real order book.
    We approximate bid/ask by offsetting the current probability by a
    configurable spread (``amm_spread``, default 1%).  This is sufficient
    for the paper-trading phase; a real-money second leg would use a
    venue with a genuine CLOB.
    """

    def __init__(self, config: dict, client: httpx.AsyncClient) -> None:
        self.config = config
        self.client = client
        self.rate_limiter = RateLimiter(rps=config.get("rps", 10))
        self.amm_spread = config.get("amm_spread", 0.01)

    async def fetch_markets(self) -> list[MarketSnapshot]:
        endpoint = f"{self.config['base_url']}/markets"
        params = {
            "limit": 1000,
            "sort": "score",
            "filter": "open",
            "contractType": "BINARY",
        }
        await self.rate_limiter.acquire()
        try:
            resp = await self.client.get(endpoint, params=params, timeout=30.0)
        except httpx.HTTPError:
            return []
        if resp.status_code != 200:
            return []
        snapshots: list[MarketSnapshot] = []
        for m in resp.json():
            try:
                prob = float(m.get("probability", 0.5))
                close_ms = m.get("closeTime")
                expiry_ts = int(close_ms / 1000) if close_ms else 0
                s = self.amm_spread
                snapshots.append(MarketSnapshot(
                    venue="manifold",
                    market_id=m["id"],
                    question=m.get("question", ""),
                    yes_bid=max(0.0, prob - s),
                    yes_ask=min(1.0, prob + s),
                    no_bid=max(0.0, (1.0 - prob) - s),
                    no_ask=min(1.0, (1.0 - prob) + s),
                    volume=float(m.get("volume24Hours", 0.0)),
                    oi=float(m.get("totalLiquidity", 0.0)),
                    expiry_ts=expiry_ts,
                ))
            except (KeyError, TypeError, ValueError):
                continue
        return snapshots

    async def fetch_orderbook(self, market_id: str) -> dict:
        """Manifold has no order book — return an empty dict."""
        return {}


async def scan_all_venues(
    config: dict,
) -> tuple[list[MarketSnapshot], list[MarketSnapshot]]:
    """Fetch all open binary markets from Polymarket and Manifold concurrently."""
    poly_cfg = {
        "base_url": config["venues"]["polymarket"]["base_url"],
        "rps": config["venues"]["polymarket"].get("rate_limit_rps", 10),
    }
    mani_cfg = {
        "base_url": config["venues"]["manifold"]["base_url"],
        "rps": config["venues"]["manifold"].get("rate_limit_rps", 10),
        "amm_spread": config["venues"]["manifold"].get("amm_spread", 0.01),
    }
    async with httpx.AsyncClient() as client:
        poly = PolymarketScanner(poly_cfg, client)
        mani = ManifoldScanner(mani_cfg, client)
        poly_markets, mani_markets = await asyncio.gather(
            poly.fetch_markets(),
            mani.fetch_markets(),
        )
    return poly_markets, mani_markets
