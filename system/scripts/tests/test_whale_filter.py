"""
test_whale_filter.py — Fixture tests for whale_desk/scripts/filter_whales.py

Run with:
  /opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_whale_filter.py -v

Or directly:
  /opt/hermes/venv/bin/python system/scripts/tests/test_whale_filter.py

Frozen thresholds (spec §3.3):
  active_trades: 5 <= n <= 10
  trailing_10d_profit: >= $2,000
"""

import sys
import os
import unittest

# Add the whale_desk scripts directory to the path so we can import filter_whales
_WHALE_SCRIPTS = os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "whale_desk", "scripts"
)
sys.path.insert(0, _WHALE_SCRIPTS)

from filter_whales import filter_whales  # noqa: E402


class TestFilterWhalesFixtures(unittest.TestCase):
    """Spec §3.3 acceptance fixtures — thresholds are frozen."""

    def test_accepts_6_trades_2500_profit(self):
        """ACCEPT: 6 active trades, $2,500 trailing profit — both criteria met."""
        traders = [{"trader_id": "T1", "active_trades": 6, "trailing_10d_profit": 2500.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 1, "Should accept trader with 6 trades / $2,500 profit")
        self.assertEqual(result[0]["trader_id"], "T1")

    def test_rejects_4_trades_5000_profit(self):
        """REJECT: 4 active trades (below min=5) — fails active_trades criterion."""
        traders = [{"trader_id": "T2", "active_trades": 4, "trailing_10d_profit": 5000.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 0, "Should reject trader with 4 trades (below minimum 5)")

    def test_rejects_8_trades_1900_profit(self):
        """REJECT: 8 active trades (in range), $1,900 profit (below $2,000 threshold)."""
        traders = [{"trader_id": "T3", "active_trades": 8, "trailing_10d_profit": 1900.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 0, "Should reject trader with $1,900 profit (below $2,000)")

    def test_boundary_min_trades_exact_profit(self):
        """ACCEPT: exactly 5 trades AND exactly $2,000 profit — both boundaries inclusive."""
        traders = [{"trader_id": "T4", "active_trades": 5, "trailing_10d_profit": 2000.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 1, "Should accept at exact boundary (5 trades, $2,000)")

    def test_boundary_max_trades_exact_profit(self):
        """ACCEPT: exactly 10 trades AND exactly $2,000 profit — both boundaries inclusive."""
        traders = [{"trader_id": "T5", "active_trades": 10, "trailing_10d_profit": 2000.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 1, "Should accept at exact boundary (10 trades, $2,000)")

    def test_rejects_above_max_trades(self):
        """REJECT: 11 active trades (above max=10) — fails active_trades criterion."""
        traders = [{"trader_id": "T6", "active_trades": 11, "trailing_10d_profit": 5000.0}]
        result = filter_whales(traders)
        self.assertEqual(len(result), 0, "Should reject trader with 11 trades (above maximum 10)")

    def test_mixed_batch_canonical(self):
        """MIXED: spec §3.3 canonical set — only the 6/$2,500 trader passes."""
        traders = [
            {"trader_id": "A", "active_trades": 6, "trailing_10d_profit": 2500.0},  # PASS
            {"trader_id": "B", "active_trades": 4, "trailing_10d_profit": 5000.0},  # FAIL: trades
            {"trader_id": "C", "active_trades": 8, "trailing_10d_profit": 1900.0},  # FAIL: profit
        ]
        result = filter_whales(traders)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["trader_id"], "A")

    def test_empty_input(self):
        """ACCEPT empty list: no error, empty output."""
        result = filter_whales([])
        self.assertEqual(result, [])

    def test_missing_active_trades_raises(self):
        """ERROR: record missing 'active_trades' field raises ValueError."""
        traders = [{"trader_id": "X", "trailing_10d_profit": 3000.0}]
        with self.assertRaises(ValueError):
            filter_whales(traders)

    def test_missing_profit_raises(self):
        """ERROR: record missing 'trailing_10d_profit' field raises ValueError."""
        traders = [{"trader_id": "X", "active_trades": 7}]
        with self.assertRaises(ValueError):
            filter_whales(traders)


if __name__ == "__main__":
    unittest.main(verbosity=2)
