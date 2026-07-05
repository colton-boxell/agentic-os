"""Risk management: exposure limits, kill switches, daily loss tracking."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .models import ArbOpportunity, Fill, PaperPosition, RiskMetrics

_log = logging.getLogger(__name__)


class RiskManager:
    """Risk management and exposure control."""

    def __init__(self, config: dict, data_dir: Path) -> None:
        rc = config["risk"]
        self.max_gross = rc["max_gross_exposure_usd"]
        self.max_net_event = rc["max_net_exposure_per_event_usd"]
        self.max_single = rc["max_single_market_usd"]
        self.daily_loss_limit = rc["daily_loss_limit_usd"]
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._kill_switch = False
        self._api_failures: dict[str, int] = {}

    def record_api_failure(self, venue: str) -> None:
        self._api_failures[venue] = self._api_failures.get(venue, 0) + 1

    def _compute_daily_pnl(self) -> float:
        """Derive realized P&L from today's fills file."""
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        fills_file = self.data_dir / f"fills_{today}.jsonl"
        if not fills_file.exists():
            return 0.0
        pnl = 0.0
        with fills_file.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                fill = json.loads(line)
                cash = fill["price"] * fill["size"]
                pnl += cash if fill["side"] == "SELL" else -cash
        return pnl

    def check_opportunity(
        self, opp: ArbOpportunity, current_metrics: RiskMetrics
    ) -> bool:
        if self._kill_switch or current_metrics.kill_switch_triggered:
            _log.warning("kill switch active — rejecting opportunity")
            return False
        if opp.max_size > self.max_single:
            _log.debug(
                "rejected: size %.2f exceeds max_single %.2f",
                opp.max_size,
                self.max_single,
            )
            return False
        if current_metrics.gross_exposure_usd + opp.max_size > self.max_gross:
            _log.debug("rejected: gross exposure limit would be breached")
            return False
        buy_snap = opp.market_pair[0]
        event_exposure = abs(
            current_metrics.net_exposure_per_event.get(buy_snap.market_id, 0.0)
        )
        if event_exposure + opp.max_size > self.max_net_event:
            _log.debug("rejected: net event exposure limit would be breached")
            return False
        return True

    def update_metrics(
        self, fills: list[Fill], positions: list[PaperPosition]
    ) -> RiskMetrics:
        gross = sum(p.size for p in positions)
        net_per_event: dict[str, float] = {}
        for p in positions:
            delta = p.size if p.side == "YES" else -p.size
            net_per_event[p.market_id] = net_per_event.get(p.market_id, 0.0) + delta

        daily_pnl = self._compute_daily_pnl()
        kill = (
            self._kill_switch
            or daily_pnl < -self.daily_loss_limit
            or gross > self.max_gross
        )
        if kill and not self._kill_switch:
            _log.warning(
                "kill switch triggered — daily_pnl=%.2f gross_exposure=%.2f",
                daily_pnl,
                gross,
            )
            self._kill_switch = True

        return RiskMetrics(
            gross_exposure_usd=gross,
            net_exposure_per_event=net_per_event,
            daily_pnl=daily_pnl,
            api_failure_counts=dict(self._api_failures),
            kill_switch_triggered=kill,
        )

    def check_kill_switches(self, metrics: RiskMetrics) -> bool:
        if metrics.kill_switch_triggered:
            self._kill_switch = True
        return metrics.kill_switch_triggered

    def persist_metrics(self, metrics: RiskMetrics) -> None:
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        path = self.data_dir / f"risk_{today}.json"
        with path.open("w", encoding="utf-8") as f:
            f.write(metrics.model_dump_json(indent=2))
        _log.debug("risk metrics written to %s", path)
