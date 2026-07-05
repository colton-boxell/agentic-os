"""Paper execution engine. Live trading gated by human + Vera approval."""

import json
import uuid
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .models import ArbOpportunity, Fill, MarketSnapshot, PaperPosition

# TODO: Live mode — requires EXECUTION_MODE=live env var + Vera approval flag in agentic-os-root


class PaperExecutor:
    """Execute arbitrage trades in paper mode with fill simulation."""

    def __init__(self, config: dict, data_dir: Path) -> None:
        self.config = config
        self.data_dir = data_dir
        exec_cfg = config.get("execution", {})
        self.slippage = Decimal(str(exec_cfg.get("slippage_bps", 10))) / Decimal("10000")
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        self.fills_file = data_dir / f"fills_{today}.jsonl"
        self.fills_file.parent.mkdir(parents=True, exist_ok=True)

    def _apply_slippage(self, price: float, is_buy: bool) -> Decimal:
        p = Decimal(str(price))
        factor = Decimal("1") + self.slippage if is_buy else Decimal("1") - self.slippage
        return (p * factor).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    def simulate_fill(
        self,
        snap: MarketSnapshot,
        side: str,
        size: float,
        opportunity_id: str,
    ) -> Fill:
        is_buy = side.upper() == "BUY"
        raw_price = snap.yes_ask if is_buy else snap.yes_bid
        exec_price = self._apply_slippage(raw_price, is_buy)
        slippage_bps = abs(float(exec_price) - raw_price) / raw_price * 10_000 if raw_price else 0.0
        return Fill(
            opportunity_id=opportunity_id,
            venue=snap.venue,
            market_id=snap.market_id,
            side=side.upper(),
            size=size,
            price=float(exec_price),
            timestamp=datetime.now(timezone.utc),
            slippage_bps=slippage_bps,
        )

    def execute_opportunity(self, opp: ArbOpportunity) -> tuple[Fill, Fill] | None:
        if opp.max_size <= 0:
            return None
        opp_id = str(uuid.uuid4())
        buy_snap, sell_snap = opp.market_pair
        fill_buy = self.simulate_fill(buy_snap, "BUY", opp.max_size, opp_id)
        fill_sell = self.simulate_fill(sell_snap, "SELL", opp.max_size, opp_id)
        self.persist_fills([fill_buy, fill_sell])
        return fill_buy, fill_sell

    def mark_to_market(
        self,
        positions: list[PaperPosition],
        snapshots: list[MarketSnapshot],
    ) -> dict[str, float]:
        snap_map = {s.market_id: s for s in snapshots}
        mtm: dict[str, float] = {}
        for pos in positions:
            snap = snap_map.get(pos.market_id)
            if not snap:
                continue
            mid = (Decimal(str(snap.yes_bid)) + Decimal(str(snap.yes_ask))) / Decimal("2")
            direction = Decimal("1") if pos.side == "YES" else Decimal("-1")
            pnl = (
                (mid - Decimal(str(pos.entry_price))) * Decimal(str(pos.size)) * direction
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            mtm[pos.market_id] = float(pnl)
        return mtm

    def persist_fills(self, fills: list[Fill]) -> None:
        with self.fills_file.open("a", encoding="utf-8") as f:
            for fill in fills:
                f.write(fill.model_dump_json() + "\n")
