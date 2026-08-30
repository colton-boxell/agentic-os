"""Assert-based self-check for chinook_monthly.py. Run directly:
    python3 -m pytest workspace/scripts/test_chinook_monthly.py
Does not call claude -p or touch the real telegram_daemon flag path."""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import chinook_monthly as cm


def test_month_window_is_previous_full_calendar_month():
    assert cm.month_window(date(2026, 9, 3)) == (date(2026, 8, 1), date(2026, 8, 31))
    assert cm.month_window(date(2026, 1, 15)) == (date(2025, 12, 1), date(2025, 12, 31))


def test_monthly_unlocked_reads_gate_file(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        gates_path = Path(tmp) / "content_gates.json"
        monkeypatch.setattr(cm, "GATES_PATH", gates_path)
        assert cm.monthly_unlocked() is False  # missing file

        gates_path.write_text(json.dumps({"monthly_unlocked": True}))
        assert cm.monthly_unlocked() is True

        gates_path.write_text(json.dumps({"monthly_unlocked": False}))
        assert cm.monthly_unlocked() is False


def test_collect_month_weeklies_filters_to_window(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        weekly_dir = Path(tmp)
        for d in ("2026-07-27", "2026-08-03", "2026-08-31", "2026-09-07"):
            (weekly_dir / f"{d}.md").write_text("post")
        monkeypatch.setattr(cm, "WEEKLY_DIR", weekly_dir)

        found = cm.collect_month_weeklies(date(2026, 8, 1), date(2026, 8, 31))
        assert [p.stem for p in found] == ["2026-08-03", "2026-08-31"]


def test_build_request_lists_each_weekly_source():
    paths = [Path("/x/2026-08-03.md"), Path("/x/2026-08-31.md")]
    req = cm.build_request("2026-08", paths)
    assert "/ars-full" in req
    assert "weekly/2026-08-03.md" in req
    assert "weekly/2026-08-31.md" in req
    assert "2026-08" in req


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
