import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from digest import render_digest

NOW = datetime.fromisoformat("2026-07-16T08:00:00-06:00")

def _lead(status="qualified"):
    return {"id": "abc123def456", "status": status, "score": 75,
            "job_summary": "EV charger install, garage", "location_area": "Mill Woods",
            "urgency": "this_month", "source": "https://kijiji.ca/1",
            "expiry": "2026-07-18T07:00:00-06:00"}

def test_digest_lists_leads_and_outreach(tmp_path):
    draft = tmp_path / "outreach_sparks_ltd.md"
    draft.write_text("Hi Sparks Ltd — ...")
    text = render_digest([_lead()], [draft], NOW)
    assert "1." in text and "Mill Woods" in text
    assert "outreach_sparks_ltd" in text
    assert "approve" in text.lower()          # reply instructions present

def test_digest_skips_non_qualified():
    text = render_digest([_lead(status="expired")], [], NOW)
    assert "Mill Woods" not in text

def test_digest_skips_already_notified():
    # unexpired lead already shown in a prior digest must not resurface
    text = render_digest([{**_lead(), "notified": True}], [], NOW)
    assert "Mill Woods" not in text

def test_signal_drought_warning(tmp_path):
    from digest import signal_drought_warning
    # three empty daily files -> warning
    for d in ("2026-07-14", "2026-07-15", "2026-07-16"):
        (tmp_path / f"signals_{d}.json").write_text("[]")
    assert signal_drought_warning(tmp_path, NOW) is not None
    # one non-empty file -> no warning
    (tmp_path / "signals_2026-07-16.json").write_text('[{"id": "x"}]')
    assert signal_drought_warning(tmp_path, NOW) is None

def test_warnings_appear_in_digest():
    text = render_digest([], [], NOW, warnings=["sources dry for 3 days"])
    assert "sources dry" in text
