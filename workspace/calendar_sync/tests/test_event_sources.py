import os, sys
from datetime import date
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "calendar_sync"))
import event_sources as es  # noqa: E402

TZ = ZoneInfo("America/Edmonton")

CFG = [
    {"key_prefix": "train:ludus-gi", "title": "Ludus Adult Gi", "category": "training",
     "weekday": "tue", "start": "18:00", "duration_min": 60, "priority": 1},
    {"key_prefix": "train:alliance-box", "title": "Alliance Boxing", "category": "training",
     "weekday": "tue", "start": "18:00", "duration_min": 90, "priority": 5},
    {"key_prefix": "grocery", "title": "Groceries", "category": "errand",
     "weekday": "sat", "start": "10:00", "duration_min": 60, "priority": 3},
]

def test_expand_emits_stable_keys_for_each_matching_date():
    # Tue 2026-07-21 .. Sun 2026-07-26 window includes one Tue and one Sat
    out = es.expand(CFG, date(2026, 7, 21), date(2026, 7, 27), TZ)
    keys = {e.key for e in out}
    assert "grocery:2026-07-25" in keys           # Sat
    # Tue 2026-07-21: boxing (prio 5) beats Ludus Gi (prio 1) at 18:00 overlap
    assert "train:alliance-box:2026-07-21" in keys
    assert "train:ludus-gi:2026-07-21" not in keys

def test_no_overlap_keeps_both():
    cfg = [
        {"key_prefix": "a", "title": "A", "category": "x", "weekday": "mon",
         "start": "06:00", "duration_min": 60, "priority": 1},
        {"key_prefix": "b", "title": "B", "category": "x", "weekday": "mon",
         "start": "18:00", "duration_min": 60, "priority": 1},
    ]
    out = es.expand(cfg, date(2026, 7, 20), date(2026, 7, 21), TZ)  # Mon only
    assert {e.key for e in out} == {"a:2026-07-20", "b:2026-07-20"}

def test_one_off_date_entry_fires_once_in_window():
    cfg = [
        {"key_prefix": "call:validation", "title": "Call block", "category": "business",
         "date": "2026-08-03", "start": "12:00", "duration_min": 30, "priority": 5,
         "description": "Sherwood Park Auto Repair — 780-467-9961"},
    ]
    out = es.expand(cfg, date(2026, 7, 27), date(2026, 8, 10), TZ)
    assert len(out) == 1
    ev = out[0]
    assert ev.key == "call:validation:2026-08-03"
    assert ev.description == "Sherwood Park Auto Repair — 780-467-9961"
    assert ev.start.hour == 12

def test_one_off_date_outside_window_is_dropped():
    cfg = [
        {"key_prefix": "call:validation", "title": "Call block", "category": "business",
         "date": "2026-08-03", "start": "12:00", "duration_min": 30, "priority": 5},
    ]
    out = es.expand(cfg, date(2026, 7, 20), date(2026, 7, 27), TZ)
    assert out == []
