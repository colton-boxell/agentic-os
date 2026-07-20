import json
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from signals import normalize_signals, write_signals

FIX = Path(__file__).parent / "fixtures"
NOW = datetime.fromisoformat("2026-07-16T07:00:00-06:00")

def test_good_fixture_normalizes():
    out = normalize_signals((FIX / "hermes_signals_good.json").read_text(), "ev_chargers", NOW)
    assert len(out) == 2
    s = out[0]
    assert s["niche"] == "ev_chargers"
    assert s["source"].startswith("https://www.kijiji.ca")
    assert s["location_area"] == "Mill Woods"
    assert len(s["id"]) == 12

def test_dirty_fixture_drops_invalid_and_strips_phone():
    out = normalize_signals((FIX / "hermes_signals_dirty.json").read_text(), "panel_upgrades", NOW)
    assert len(out) == 1                      # two records lack required fields
    assert "780-555-0199" not in out[0]["job_summary"]   # PII rule: no scraped contact info

def test_not_json_returns_empty():
    assert normalize_signals("Ren timed out, sorry", "ev_chargers", NOW) == []

def test_placeholder_urls_are_rejected():
    # Hermes fills url with a placeholder when the research had no real link;
    # these must never become leads (they render as null/garbage links).
    raw = json.dumps([
        {"summary": "EV charger install wanted", "url": "null", "area": "Oliver", "urgency": "asap"},
        {"summary": "Tesla charger quote", "url": "N/A", "area": "Windermere", "urgency": "asap"},
        {"summary": "panel upgrade help", "url": "#", "area": "Beverly", "urgency": "asap"},
        {"summary": "no scheme host", "url": "kijiji.ca/adId=5", "area": "Downtown", "urgency": "asap"},
        {"summary": "real EV charger install", "url": "https://www.kijiji.ca/v-view?adId=9",
         "area": "Mill Woods", "urgency": "asap"},
    ])
    out = normalize_signals(raw, "ev_chargers", NOW)
    assert len(out) == 1
    assert out[0]["source"] == "https://www.kijiji.ca/v-view?adId=9"

def test_write_signals_merges_same_day(tmp_path):
    a = normalize_signals((FIX / "hermes_signals_good.json").read_text(), "ev_chargers", NOW)
    p1 = write_signals(a[:1], tmp_path, NOW)
    p2 = write_signals(a, tmp_path, NOW)      # includes a[0] again — must not duplicate
    assert p1 == p2
    assert len(json.loads(p2.read_text())) == 2
