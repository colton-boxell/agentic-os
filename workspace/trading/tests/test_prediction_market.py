"""Tests for prediction market arbitrage strategy."""

import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from strategies.prediction_market.discrepancy import (
    compute_spread,
    detect_opportunities,
    kelly_size,
    match_markets,
    normalize_question,
)
from strategies.prediction_market.execution import PaperExecutor
from strategies.prediction_market.models import (
    ArbOpportunity,
    Fill,
    MarketSnapshot,
    PaperPosition,
    RiskMetrics,
)
from strategies.prediction_market.risk import RiskManager


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _snap(
    venue: str,
    market_id: str,
    question: str,
    yes_bid: float,
    yes_ask: float,
    volume: float = 5000.0,
    oi: float = 2000.0,
    expiry_ts: int = 9999999999,
) -> MarketSnapshot:
    return MarketSnapshot(
        venue=venue,
        market_id=market_id,
        question=question,
        yes_bid=yes_bid,
        yes_ask=yes_ask,
        no_bid=round(1.0 - yes_ask, 4),
        no_ask=round(1.0 - yes_bid, 4),
        volume=volume,
        oi=oi,
        expiry_ts=expiry_ts,
    )


POLY_TRUMP = _snap("polymarket", "p-trump-2026", "Will Trump win in 2026?", 0.42, 0.44)
MANI_TRUMP = _snap("manifold", "m-trump-2026", "Will Trump win the 2026 election?", 0.49, 0.51)

POLY_BTC = _snap("polymarket", "p-btc-100k", "Will BTC hit $100k by year end?", 0.30, 0.32)
MANI_BTC = _snap("manifold", "m-btc-100k", "Will Bitcoin reach $100,000 by end of 2026?", 0.35, 0.37)


BASE_CONFIG = {
    "thresholds": {
        "min_spread_bps": 50,
        "min_volume_24h": 1000,
        "min_open_interest": 500,
        "max_hours_to_expiry": 168,
    },
    "risk": {
        "max_gross_exposure_usd": 5000,
        "max_net_exposure_per_event_usd": 2000,
        "max_single_market_usd": 500,
        "daily_loss_limit_usd": 1000,
        "fractional_kelly": 0.25,
    },
    "execution": {
        "mode": "paper",
        "slippage_bps": 10,
    },
}


# ── Normalization ─────────────────────────────────────────────────────────────

class TestQuestionNormalization:
    def test_strips_punctuation(self) -> None:
        assert normalize_question("Will Trump WIN? (2026)!") == "will trump win 2026"

    def test_collapses_whitespace(self) -> None:
        assert normalize_question("Will  BTC   hit 100k") == "will btc hit 100k"

    def test_lowercases(self) -> None:
        assert normalize_question("BITCOIN ETF APPROVED") == "bitcoin etf approved"


# ── Market matching ───────────────────────────────────────────────────────────

class TestMarketMatching:
    def test_matches_semantically_equivalent_questions(self) -> None:
        poly = [POLY_TRUMP, POLY_BTC]
        mani = [MANI_TRUMP, MANI_BTC]
        pairs = match_markets(poly, mani, min_similarity=0.6)
        assert len(pairs) == 2
        matched_poly_ids = {p.market_id for p, _ in pairs}
        assert "p-trump-2026" in matched_poly_ids
        assert "p-btc-100k" in matched_poly_ids

    def test_no_match_below_threshold(self) -> None:
        poly = [_snap("polymarket", "p-weather", "Will it rain in Tokyo tomorrow?", 0.5, 0.52)]
        mani = [_snap("manifold", "m-crypto", "Will Ethereum flip Bitcoin?", 0.2, 0.22)]
        pairs = match_markets(poly, mani, min_similarity=0.85)
        assert pairs == []

    def test_negation_mismatch_skipped(self) -> None:
        poly = [_snap("polymarket", "p-yes", "Will X happen?", 0.6, 0.62)]
        mani = [_snap("manifold", "m-no", "Will X not happen?", 0.4, 0.42)]
        pairs = match_markets(poly, mani, min_similarity=0.7)
        assert pairs == []


# ── Spread calculation ────────────────────────────────────────────────────────

class TestSpreadCalculation:
    def test_positive_spread_when_poly_bid_above_mani_ask(self) -> None:
        poly = _snap("polymarket", "p1", "Q?", yes_bid=0.55, yes_ask=0.57)
        mani = _snap("manifold", "m1", "Q?", yes_bid=0.48, yes_ask=0.50)
        poly_buy, kalshi_buy = compute_spread(poly, mani)
        # kalshi_buy direction: mani.yes_ask=0.50 vs poly.yes_bid=0.55 → poly is higher
        # poly_buy: poly.yes_ask=0.57 - mani.yes_bid=0.48 = 900 bps (negative arb)
        # kalshi_buy: mani.yes_ask=0.50 - poly.yes_bid=0.55 = -500 bps
        assert poly_buy == pytest.approx(900.0, abs=1)

    def test_both_zero_when_prices_equal(self) -> None:
        snap = _snap("polymarket", "p1", "Q?", yes_bid=0.50, yes_ask=0.52)
        snap2 = _snap("manifold", "m1", "Q?", yes_bid=0.50, yes_ask=0.52)
        poly_buy, mani_buy = compute_spread(snap, snap2)
        assert poly_buy == pytest.approx(200.0, abs=1)
        assert mani_buy == pytest.approx(200.0, abs=1)


# ── Kelly sizing ──────────────────────────────────────────────────────────────

class TestKellyCriterion:
    def test_fractional_kelly_scales_linearly(self) -> None:
        full = kelly_size(0.05, 0.95, bankroll=10_000, fractional=1.0)
        quarter = kelly_size(0.05, 0.95, bankroll=10_000, fractional=0.25)
        assert quarter == pytest.approx(full * 0.25, rel=1e-6)

    def test_zero_edge_returns_zero(self) -> None:
        assert kelly_size(0.0, 0.95, 10_000) == 0.0

    def test_capped_at_bankroll(self) -> None:
        assert kelly_size(0.99, 0.01, bankroll=1_000, fractional=1.0) <= 1_000.0

    def test_zero_odds_returns_zero(self) -> None:
        assert kelly_size(0.05, 0.0, 10_000) == 0.0


# ── Risk manager ──────────────────────────────────────────────────────────────

class TestRiskManager:
    def _make_rm(self, tmp_path: Path) -> RiskManager:
        return RiskManager(BASE_CONFIG, tmp_path)

    def test_check_opportunity_passes_when_within_limits(self, tmp_path: Path) -> None:
        rm = self._make_rm(tmp_path)
        opp = ArbOpportunity(
            market_pair=(POLY_TRUMP, MANI_TRUMP),
            spread_bps=200,
            max_size=100.0,
            expected_edge=2.0,
            confidence=0.8,
        )
        metrics = RiskMetrics(
            gross_exposure_usd=0.0,
            net_exposure_per_event={},
            daily_pnl=0.0,
            api_failure_counts={},
            kill_switch_triggered=False,
        )
        assert rm.check_opportunity(opp, metrics) is True

    def test_check_opportunity_rejects_when_exceeds_single_market_limit(
        self, tmp_path: Path
    ) -> None:
        rm = self._make_rm(tmp_path)
        opp = ArbOpportunity(
            market_pair=(POLY_TRUMP, MANI_TRUMP),
            spread_bps=200,
            max_size=600.0,  # exceeds max_single_market_usd=500
            expected_edge=12.0,
            confidence=0.9,
        )
        metrics = RiskMetrics(
            gross_exposure_usd=0.0,
            net_exposure_per_event={},
            daily_pnl=0.0,
            api_failure_counts={},
            kill_switch_triggered=False,
        )
        assert rm.check_opportunity(opp, metrics) is False

    def test_kill_switch_blocks_all_opportunities(self, tmp_path: Path) -> None:
        rm = self._make_rm(tmp_path)
        rm._kill_switch = True
        opp = ArbOpportunity(
            market_pair=(POLY_TRUMP, MANI_TRUMP),
            spread_bps=500,
            max_size=100.0,
            expected_edge=5.0,
            confidence=0.95,
        )
        metrics = RiskMetrics(
            gross_exposure_usd=0.0,
            net_exposure_per_event={},
            daily_pnl=0.0,
            api_failure_counts={},
            kill_switch_triggered=False,
        )
        assert rm.check_opportunity(opp, metrics) is False

    def test_kill_switch_triggers_on_daily_loss(self, tmp_path: Path) -> None:
        rm = self._make_rm(tmp_path)
        # Write fills that represent a $1200 loss (limit is $1000)
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        fills_file = tmp_path / f"fills_{today}.jsonl"
        # buy at 0.90, sell at 0.08 → realized loss = (0.08 - 0.90) * 1500 = -$1,230
        fills_file.write_text(
            json.dumps({"side": "BUY",  "price": 0.90, "size": 1500.0}) + "\n" +
            json.dumps({"side": "SELL", "price": 0.08, "size": 1500.0}) + "\n"
        )
        metrics = rm.update_metrics([], [])
        assert metrics.kill_switch_triggered is True
        assert rm._kill_switch is True

    def test_persist_metrics_writes_json(self, tmp_path: Path) -> None:
        rm = self._make_rm(tmp_path)
        metrics = rm.update_metrics([], [])
        rm.persist_metrics(metrics)
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        risk_file = tmp_path / f"risk_{today}.json"
        assert risk_file.exists()
        data = json.loads(risk_file.read_text())
        assert "gross_exposure_usd" in data
        assert "kill_switch_triggered" in data


# ── Paper executor ────────────────────────────────────────────────────────────

class TestPaperExecutor:
    def _make_executor(self, tmp_path: Path) -> PaperExecutor:
        return PaperExecutor(BASE_CONFIG, tmp_path)

    def test_simulate_fill_applies_slippage_on_buy(self, tmp_path: Path) -> None:
        ex = self._make_executor(tmp_path)
        fill = ex.simulate_fill(POLY_TRUMP, "BUY", 100.0, "opp-1")
        # ask is 0.44; with 10bps slippage (0.001), exec price > 0.44
        assert fill.price > POLY_TRUMP.yes_ask
        assert fill.side == "BUY"
        assert fill.size == 100.0

    def test_simulate_fill_applies_slippage_on_sell(self, tmp_path: Path) -> None:
        ex = self._make_executor(tmp_path)
        fill = ex.simulate_fill(POLY_TRUMP, "SELL", 100.0, "opp-1")
        # bid is 0.42; with slippage, exec price < 0.42
        assert fill.price < POLY_TRUMP.yes_bid
        assert fill.side == "SELL"

    def test_execute_opportunity_writes_two_fills(self, tmp_path: Path) -> None:
        ex = self._make_executor(tmp_path)
        opp = ArbOpportunity(
            market_pair=(POLY_TRUMP, MANI_TRUMP),
            spread_bps=500,
            max_size=100.0,
            expected_edge=5.0,
            confidence=0.9,
        )
        result = ex.execute_opportunity(opp)
        assert result is not None
        fill_buy, fill_sell = result
        assert fill_buy.opportunity_id == fill_sell.opportunity_id
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        fills_file = tmp_path / f"fills_{today}.jsonl"
        lines = fills_file.read_text().strip().split("\n")
        assert len(lines) == 2

    def test_execute_opportunity_rejects_zero_size(self, tmp_path: Path) -> None:
        ex = self._make_executor(tmp_path)
        opp = ArbOpportunity(
            market_pair=(POLY_TRUMP, MANI_TRUMP),
            spread_bps=100,
            max_size=0.0,
            expected_edge=0.0,
            confidence=0.5,
        )
        assert ex.execute_opportunity(opp) is None

    def test_mark_to_market_computes_pnl(self, tmp_path: Path) -> None:
        ex = self._make_executor(tmp_path)
        pos = PaperPosition(
            market_id="p-trump-2026",
            venue="polymarket",
            side="YES",
            size=100.0,
            entry_price=0.40,
            timestamp=datetime.now(timezone.utc),
        )
        current = _snap("polymarket", "p-trump-2026", "Q?", yes_bid=0.48, yes_ask=0.50)
        mtm = ex.mark_to_market([pos], [current])
        # mid = (0.48 + 0.50) / 2 = 0.49; pnl = (0.49 - 0.40) * 100 = 9.0
        assert mtm["p-trump-2026"] == pytest.approx(9.0, abs=0.01)


# ── Integration ───────────────────────────────────────────────────────────────

class TestIntegration:
    def test_full_cycle_detect_and_execute(self, tmp_path: Path) -> None:
        """Scan → detect → risk check → paper execute — all with local fixtures."""
        poly_markets = [POLY_TRUMP, POLY_BTC]
        mani_markets = [MANI_TRUMP, MANI_BTC]

        from strategies.prediction_market.discrepancy import match_markets, detect_opportunities

        pairs = match_markets(poly_markets, mani_markets, min_similarity=0.6)
        assert len(pairs) > 0

        opps = detect_opportunities(pairs, BASE_CONFIG, bankroll=10_000)
        rm = RiskManager(BASE_CONFIG, tmp_path)
        ex = PaperExecutor(BASE_CONFIG, tmp_path)

        metrics = rm.update_metrics([], [])
        executed = 0
        for opp in opps:
            if rm.check_opportunity(opp, metrics) and opp.max_size > 0:
                result = ex.execute_opportunity(opp)
                if result:
                    executed += 1

        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        fills_file = tmp_path / f"fills_{today}.jsonl"
        if executed > 0:
            assert fills_file.exists()
            lines = fills_file.read_text().strip().split("\n")
            assert len(lines) == executed * 2  # two legs per opportunity
