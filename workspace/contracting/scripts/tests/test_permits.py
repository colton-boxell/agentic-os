import json
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from permits import build_query_url, permits_to_signals, _parse_records, _urgency

FIX = Path(__file__).parent / "fixtures"
NOW = datetime.fromisoformat("2026-07-24T07:00:00-06:00")
SRC = "https://data.edmonton.ca/resource/24uj-dj8v.json?fixture=1"


def test_fixture_parses_and_normalizes():
    raw = (FIX / "permits_raw.json").read_text()
    out = permits_to_signals(raw, "ev_chargers", SRC, NOW)
    assert len(out) == 3
    assert all(s["niche"] == "ev_chargers" for s in out)
    assert all(len(s["id"]) == 12 for s in out)
    ev = next(s for s in out if "EV Charger" in s["job_summary"])
    assert ev["location_area"] == "HODGSON"


def test_source_links_to_the_specific_row():
    # A shared batch query URL returns every permit in the scan, not the one
    # named in the lead — source must be scoped to that record's row_id.
    raw = (FIX / "permits_raw.json").read_text()
    out = permits_to_signals(raw, "ev_chargers", SRC, NOW)
    ev = next(s for s in out if "EV Charger" in s["job_summary"])
    assert ev["source"] == "https://data.edmonton.ca/resource/24uj-dj8v.json?row_id=1-100002"


def test_source_falls_back_to_batch_url_without_row_id():
    raw = '=== u ===\n```json\n[{"issue_date":"2026-07-20T00:00:00.000","job_category":"Home Improvement","job_description":"To install an EV Charger.","address":"1 MAIN ST NW","neighbourhood":"DOWNTOWN"}]\n```'
    out = permits_to_signals(raw, "ev_chargers", SRC, NOW)
    assert out[0]["source"] == SRC


def test_urgency_buckets_by_permit_age():
    assert _urgency("2026-07-20T00:00:00.000", NOW) == "this_week"
    assert _urgency("2026-07-01T00:00:00.000", NOW) == "this_month"
    assert _urgency("2025-01-01T00:00:00.000", NOW) == "flexible"
    assert _urgency("not-a-date", NOW) == "unknown"


def test_truncated_json_recovers_whole_records():
    # Ren's scrape lane truncates at a fixed char count — simulate a cut
    # mid-record and confirm we keep the complete ones, not garbage.
    good = '{"issue_date":"2026-07-20T00:00:00.000","job_category":"Home Improvement","job_description":"To install an EV Charger.","address":"1 MAIN ST NW","neighbourhood":"DOWNTOWN"}'
    truncated = f'=== url ===\n```json\n[{good}\n,{{"issue_date":"2026-07-19T00:00:00.000","job_desc'
    records = _parse_records(truncated)
    assert records == [json.loads(good)]


def test_records_missing_required_fields_are_skipped():
    raw = json.dumps([
        {"issue_date": "2026-07-20T00:00:00.000", "job_category": "Home Improvement",
         "job_description": "", "address": "1 MAIN ST NW", "neighbourhood": "DOWNTOWN"},
        {"issue_date": "2026-07-20T00:00:00.000", "job_category": "Home Improvement",
         "job_description": "Real permit", "address": "", "neighbourhood": "DOWNTOWN"},
    ])
    assert permits_to_signals(raw, "ev_chargers", SRC, NOW) == []


def test_build_query_url_uses_lookback_and_keywords():
    cfg = {"dataset_url": "https://data.edmonton.ca/resource/24uj-dj8v.json",
           "lookback_days": 45, "limit": 12, "keywords": ["EV CHARG", "SOLAR"]}
    url = build_query_url(cfg, NOW)
    assert url.startswith(cfg["dataset_url"] + "?")
    assert "%24limit=12" in url
    assert "EV+CHARG" in url or "EV%20CHARG" in url
