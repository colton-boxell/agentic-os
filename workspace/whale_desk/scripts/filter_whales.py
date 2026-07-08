#!/usr/bin/env python3
"""
filter_whales.py — Deterministic filter for Whale Desk candidate traders.

Filters a list of trader records (from the Polymarket leaderboard) to those
who meet BOTH of the following criteria (frozen per spec §3.3):

  - active_trades: 5 <= active_trades <= 10  (inclusive)
  - trailing_10d_profit: >= 2000.0  (USD)

These thresholds are frozen. Do not change them without Board approval.

INPUT (stdin or file): JSON array of trader objects. Each object must have:
  {
    "trader_id": "<str>",
    "active_trades": <int>,
    "trailing_10d_profit": <float>   # USD
  }

OUTPUT (stdout): JSON array of trader objects that pass both criteria.

EXIT CODES:
  0 — success (0 or more traders passed; check stdout)
  1 — input parse error or missing required field

USAGE:
  python3 filter_whales.py leaderboard_raw.json
  cat leaderboard_raw.json | python3 filter_whales.py
"""

import json
import sys


# ---------------------------------------------------------------------------
# Frozen thresholds (spec §3.3)
# ---------------------------------------------------------------------------
MIN_ACTIVE_TRADES = 5
MAX_ACTIVE_TRADES = 10
MIN_TRAILING_PROFIT = 2000.0


def filter_whales(traders: list) -> list:
    """
    Return the subset of traders matching BOTH:
      5 <= active_trades <= 10
      trailing_10d_profit >= 2000.0

    Raises ValueError for records missing required fields.
    """
    result = []
    for i, t in enumerate(traders):
        if "active_trades" not in t:
            raise ValueError(f"record {i}: missing 'active_trades'")
        if "trailing_10d_profit" not in t:
            raise ValueError(f"record {i}: missing 'trailing_10d_profit'")

        active = int(t["active_trades"])
        profit = float(t["trailing_10d_profit"])

        if MIN_ACTIVE_TRADES <= active <= MAX_ACTIVE_TRADES and profit >= MIN_TRAILING_PROFIT:
            result.append(t)

    return result


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
        try:
            with open(path) as fh:
                raw = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            sys.stderr.write(f"ERROR: cannot read {path}: {exc}\n")
            sys.exit(1)
    else:
        try:
            raw = json.load(sys.stdin)
        except json.JSONDecodeError as exc:
            sys.stderr.write(f"ERROR: invalid JSON on stdin: {exc}\n")
            sys.exit(1)

    if not isinstance(raw, list):
        sys.stderr.write("ERROR: input must be a JSON array of trader objects\n")
        sys.exit(1)

    try:
        passed = filter_whales(raw)
    except ValueError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        sys.exit(1)

    print(json.dumps(passed, indent=2))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------
# Fixture tests (run with: python3 filter_whales.py --test)
# ---------------------------------------------------------------------------
if "--test" in sys.argv:
    import unittest

    class TestFilterWhales(unittest.TestCase):

        def _run(self, traders):
            return filter_whales(traders)

        def test_accepts_6_trades_2500_profit(self):
            """Accepts: 6 active trades, $2,500 trailing profit."""
            traders = [{"trader_id": "A", "active_trades": 6, "trailing_10d_profit": 2500.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["trader_id"], "A")

        def test_rejects_4_trades_5000_profit(self):
            """Rejects: 4 active trades (below min=5), $5,000 profit."""
            traders = [{"trader_id": "B", "active_trades": 4, "trailing_10d_profit": 5000.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 0)

        def test_rejects_8_trades_1900_profit(self):
            """Rejects: 8 active trades (in range), $1,900 profit (below min=$2,000)."""
            traders = [{"trader_id": "C", "active_trades": 8, "trailing_10d_profit": 1900.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 0)

        def test_boundary_5_trades_2000_profit(self):
            """Accepts boundary: exactly 5 trades, exactly $2,000 profit."""
            traders = [{"trader_id": "D", "active_trades": 5, "trailing_10d_profit": 2000.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 1)

        def test_boundary_10_trades_2000_profit(self):
            """Accepts boundary: exactly 10 trades, exactly $2,000 profit."""
            traders = [{"trader_id": "E", "active_trades": 10, "trailing_10d_profit": 2000.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 1)

        def test_rejects_11_trades_5000_profit(self):
            """Rejects: 11 active trades (above max=10), $5,000 profit."""
            traders = [{"trader_id": "F", "active_trades": 11, "trailing_10d_profit": 5000.0}]
            result = self._run(traders)
            self.assertEqual(len(result), 0)

        def test_mixed_batch(self):
            """Only the qualifying traders pass in a mixed batch."""
            traders = [
                {"trader_id": "A", "active_trades": 6, "trailing_10d_profit": 2500.0},   # PASS
                {"trader_id": "B", "active_trades": 4, "trailing_10d_profit": 5000.0},   # FAIL (too few trades)
                {"trader_id": "C", "active_trades": 8, "trailing_10d_profit": 1900.0},   # FAIL (profit too low)
            ]
            result = self._run(traders)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["trader_id"], "A")

    # Run tests, suppress normal main() behavior
    sys.argv = [sys.argv[0]]  # strip --test so unittest doesn't see it
    unittest.main(verbosity=2)
