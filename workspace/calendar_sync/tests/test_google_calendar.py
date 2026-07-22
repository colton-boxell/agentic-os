import os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "calendar_sync"))
import google_calendar as gc  # noqa: E402
import event_sources as es  # noqa: E402

TZ = ZoneInfo("America/Edmonton")

class _FakeEvents:
    def __init__(self, store): self.store = store
    def list(self, **kw):
        self._last = kw
        return self
    def execute(self):
        return {"items": self.store}

class _FakeService:
    def __init__(self, items): self._events = _FakeEvents(items)
    def events(self): return self._events

def test_to_google_event_tags_owner_key():
    client = gc.CalendarClient(_FakeService([]), TZ)
    d = es.DesiredEvent("grocery:2026-07-25", "Groceries",
        datetime(2026,7,25,10,0,tzinfo=TZ), datetime(2026,7,25,11,0,tzinfo=TZ), "errand")
    body = client.to_google_event(d)
    assert body["extendedProperties"]["private"]["agentic_os"] == "grocery:2026-07-25"
    assert body["summary"] == "Groceries"
    assert body["start"]["dateTime"].startswith("2026-07-25T10:00")

def test_list_owned_keys_by_tag():
    items = [
        {"id": "e1", "extendedProperties": {"private": {"agentic_os": "grocery:2026-07-25"}}},
        {"id": "e2"},   # untagged manual event -> ignored
    ]
    client = gc.CalendarClient(_FakeService(items), TZ)
    owned = client.list_owned("2026-07-25T00:00:00-06:00", "2026-08-08T00:00:00-06:00")
    assert list(owned.keys()) == ["grocery:2026-07-25"]
    assert owned["grocery:2026-07-25"]["id"] == "e1"
