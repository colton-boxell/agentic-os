"""Assert-based self-check for check_linkedin_token_expiry.py. Run directly:
    python3 -m pytest system/scripts/tests/test_check_linkedin_token_expiry.py
Never touches the real Postiz DB — fetch_token_expiration() is monkeypatched."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

_SCRIPTS = os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"), "system", "scripts"
)
sys.path.insert(0, _SCRIPTS)

import check_linkedin_token_expiry as clte  # noqa: E402


def test_writes_flag_when_within_warn_window(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        flag = Path(tmp) / "flag"
        monkeypatch.setattr(clte, "FLAG_PATH", flag)
        monkeypatch.setattr(clte, "fetch_token_expiration",
                            lambda: datetime.now() + timedelta(days=3))
        clte.main()
        assert flag.exists()
        assert "Reconnect:" in flag.read_text()
        assert clte.RECONNECT_URL in flag.read_text()


def test_clears_flag_once_safely_past_warn_window(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        flag = Path(tmp) / "flag"
        flag.write_text("stale warning")
        monkeypatch.setattr(clte, "FLAG_PATH", flag)
        monkeypatch.setattr(clte, "fetch_token_expiration",
                            lambda: datetime.now() + timedelta(days=52))
        clte.main()
        assert not flag.exists()


def test_no_flag_written_on_db_query_failure(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        flag = Path(tmp) / "flag"
        monkeypatch.setattr(clte, "FLAG_PATH", flag)
        monkeypatch.setattr(clte, "fetch_token_expiration", lambda: None)
        clte.main()
        assert not flag.exists()


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
