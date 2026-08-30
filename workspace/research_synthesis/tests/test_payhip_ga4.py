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


class _FakeValue:
    def __init__(self, value):
        self.value = value


class _FakeRow:
    def __init__(self, dims, metrics):
        self.dimension_values = [_FakeValue(d) for d in dims]
        self.metric_values = [_FakeValue(m) for m in metrics]


class _FakeResponse:
    def __init__(self, rows):
        self.rows = rows


class _FakeClient:
    def __init__(self, rows):
        self._rows = rows
        self.last_request = None

    def run_report(self, req):
        self.last_request = req
        return _FakeResponse(self._rows)


def test_chinook_top_pages_returns_path_and_view_count():
    client = _FakeClient([
        _FakeRow(["/daily/2026-08-29/"], ["5"]),
        _FakeRow(["/"], ["7"]),
    ])
    pages = payhip_ga4.chinook_top_pages(client, "123", 30)
    assert pages == [
        {"page_path": "/daily/2026-08-29/", "views": 5},
        {"page_path": "/", "views": 7},
    ]
    # filtered to the chinook host, not payhip's
    assert client.last_request.dimension_filter.filter.string_filter.value == payhip_ga4.CHINOOK_HOST


if __name__ == "__main__":
    test_daily_streak_counts_consecutive_days_ending_today()
    test_daily_streak_stops_at_first_gap()
    test_daily_streak_zero_when_today_missing()
    test_chinook_top_pages_returns_path_and_view_count()
    print("ok")
