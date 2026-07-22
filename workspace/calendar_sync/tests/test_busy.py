import os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "calendar_sync"))
import busy  # noqa: E402
import event_sources as es  # noqa: E402

TZ = ZoneInfo("America/Edmonton")

def _ev(start, end, transparency="opaque", all_day=False):
    if all_day:
        return {"start": {"date": "2026-07-21"}, "end": {"date": "2026-07-22"}}
    return {"start": {"dateTime": start}, "end": {"dateTime": end},
            "transparency": transparency}

def test_all_day_and_free_are_not_busy():
    raw = [
        _ev(None, None, all_day=True),
        _ev("2026-07-21T09:00:00-06:00", "2026-07-21T10:00:00-06:00", transparency="transparent"),
        _ev("2026-07-21T18:00:00-06:00", "2026-07-21T19:30:00-06:00"),
    ]
    intervals = busy.busy_intervals(raw)
    assert len(intervals) == 1          # only the opaque timed event

def test_partition_flags_overlap_only():
    d = es.DesiredEvent("k", "T",
        datetime(2026, 7, 21, 18, 0, tzinfo=TZ),
        datetime(2026, 7, 21, 19, 0, tzinfo=TZ), "training")
    busy_work = [(datetime(2026, 7, 21, 18, 30, tzinfo=TZ),
                  datetime(2026, 7, 21, 22, 0, tzinfo=TZ))]
    clear, conflicting = busy.partition([d], busy_work)
    assert conflicting and not clear
    clear2, conflicting2 = busy.partition([d], [(datetime(2026,7,21,6,0,tzinfo=TZ),
                                                 datetime(2026,7,21,7,0,tzinfo=TZ))])
    assert clear2 and not conflicting2
