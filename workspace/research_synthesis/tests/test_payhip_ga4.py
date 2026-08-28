"""Self-check for payhip_ga4.py's pure-logic gate pieces (no GA4 network calls)."""
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import payhip_ga4  # noqa: E402


def test_daily_streak_counts_consecutive_days_ending_today():
    with tempfile.TemporaryDirectory() as tmp:
        payhip_ga4.DAILY_DIR = Path(tmp)
        today = datetime(2026, 8, 28)
        for d in ("2026-08-26", "2026-08-27", "2026-08-28"):
            (payhip_ga4.DAILY_DIR / f"{d}.md").write_text("x")
        assert payhip_ga4.daily_streak(today) == 3


def test_daily_streak_stops_at_first_gap():
    with tempfile.TemporaryDirectory() as tmp:
        payhip_ga4.DAILY_DIR = Path(tmp)
        today = datetime(2026, 8, 28)
        # gap on 08-24 (matches the real crash-loop gap this mirrors)
        for d in ("2026-08-25", "2026-08-26", "2026-08-27", "2026-08-28"):
            (payhip_ga4.DAILY_DIR / f"{d}.md").write_text("x")
        (payhip_ga4.DAILY_DIR / "2026-08-20.md").write_text("x")
        assert payhip_ga4.daily_streak(today) == 4


def test_daily_streak_zero_when_today_missing():
    with tempfile.TemporaryDirectory() as tmp:
        payhip_ga4.DAILY_DIR = Path(tmp)
        today = datetime(2026, 8, 28)
        (payhip_ga4.DAILY_DIR / "2026-08-27.md").write_text("x")
        assert payhip_ga4.daily_streak(today) == 0


if __name__ == "__main__":
    test_daily_streak_counts_consecutive_days_ending_today()
    test_daily_streak_stops_at_first_gap()
    test_daily_streak_zero_when_today_missing()
    print("ok")
