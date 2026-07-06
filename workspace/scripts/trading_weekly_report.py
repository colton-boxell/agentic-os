#!/usr/bin/env python3
"""trading_weekly_report.py — weekly paper-trading performance summary.

Reads EOD equity snapshots, the trade log, and portfolio state; prints a plain
text report to stdout for the shell wrapper to deliver via Telegram. Never
raises on missing/short data — degrades to "insufficient history" wording.
"""
from __future__ import annotations

import csv
import json
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

DATA_DIR = Path("/opt/data/agentic-os-root/data/trading")
TRADE_LOG = Path("/opt/data/agentic-os-root/workspace/trading/performance_log.csv")
PORTFOLIO = DATA_DIR / "portfolio_state.json"

EQUITY_RE = re.compile(r"Equity:\s*\$([\d,]+\.?\d*)\s*\(([+-])\$([\d,]+\.?\d*) today\)")
SNAPSHOT_RE = re.compile(r"eod_snapshot_(\d{4}-\d{2}-\d{2})\.txt")


def load_equity_series() -> list[tuple[date, float, float]]:
    """[(day, equity, daily_change)] sorted by day, from all EOD snapshots."""
    series = []
    for f in sorted(DATA_DIR.glob("eod_snapshot_*.txt")):
        m_date = SNAPSHOT_RE.search(f.name)
        if not m_date:
            continue
        m = EQUITY_RE.search(f.read_text())
        if not m:
            continue
        equity = float(m.group(1).replace(",", ""))
        change = float(m.group(3).replace(",", "")) * (1 if m.group(2) == "+" else -1)
        series.append((date.fromisoformat(m_date.group(1)), equity, change))
    return series


def max_drawdown(equities: list[float]) -> float:
    peak, worst = float("-inf"), 0.0
    for e in equities:
        peak = max(peak, e)
        worst = min(worst, (e - peak) / peak if peak > 0 else 0.0)
    return worst


def sharpe(daily_returns: list[float]) -> float | None:
    if len(daily_returns) < 20:  # under ~a trading month the ratio is pure noise
        return None
    mean = sum(daily_returns) / len(daily_returns)
    var = sum((r - mean) ** 2 for r in daily_returns) / (len(daily_returns) - 1)
    sd = math.sqrt(var)
    if sd == 0:
        return None
    return (mean / sd) * math.sqrt(252)


def week_trades(cutoff: datetime) -> tuple[int, float]:
    if not TRADE_LOG.exists():
        return 0, 0.0
    n, pnl = 0, 0.0
    with TRADE_LOG.open() as fh:
        for row in csv.DictReader(fh):
            try:
                ts = datetime.fromisoformat(row["timestamp"])
            except (KeyError, ValueError):
                continue
            if ts >= cutoff:
                n += 1
                try:
                    pnl += float(row.get("pnl", 0) or 0)
                except ValueError:
                    pass
    return n, pnl


def main() -> None:
    today = date.today()
    lines = [f"📊 Trading weekly report — week ending {today}"]

    series = load_equity_series()
    if series:
        latest_day, latest_eq, _ = series[-1]
        week_ago = today - timedelta(days=7)
        week_points = [p for p in series if p[0] > week_ago]
        lines.append(f"Equity: ${latest_eq:,.2f} (as of {latest_day})")
        if len(week_points) >= 2:
            week_pnl = week_points[-1][1] - week_points[0][1] + week_points[0][2]
            lines.append(f"Week P&L: ${week_pnl:+,.2f}")
        elif len(series) >= 2:
            lines.append("Week P&L: insufficient snapshots this week")
        returns = [
            chg / (eq - chg) for _, eq, chg in series if eq - chg > 0
        ]
        s = sharpe(returns)
        lines.append(
            f"Sharpe (all history, annualized): {s:.2f}" if s is not None
            else f"Sharpe: insufficient history ({len(returns)} daily points, need 20+)"
        )
        dd = max_drawdown([eq for _, eq, _ in series])
        lines.append(f"Max drawdown: {dd:.2%}")
    else:
        lines.append("No EOD equity snapshots found — trading cycle may not be running.")

    n, pnl = week_trades(datetime.now() - timedelta(days=7))
    lines.append(f"Trades closed this week: {n} (realized P&L ${pnl:+,.2f})")

    try:
        port = json.loads(PORTFOLIO.read_text())
        positions = port.get("positions") or port.get("open_positions") or {}
        lines.append(f"Open positions: {len(positions)}")
    except (OSError, json.JSONDecodeError):
        lines.append("Open positions: portfolio_state.json unreadable")

    lines.append("Constraint: paper capital only — 6-month positive Sharpe required before live.")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
