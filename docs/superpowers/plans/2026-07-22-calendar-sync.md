# Two-Way Google Calendar Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Daily, expand the OS's recurring commitments onto Colton's primary Google Calendar (idempotently, OS-owned only), read busy blocks across all his calendars, and Telegram-alert conflicts instead of double-booking.

**Architecture:** A new `workspace/calendar_sync/` utility (workspace_only, like `grocery_planning`): a pure config→events expander, pure busy/conflict logic, a thin Google Calendar client that takes an injected API `service` (so its logic is unit-testable with a fake), and an orchestrator with alert-dedupe state and `--dry-run`. A daily cron drives it. OAuth bootstrap is a separate one-time script the user runs.

**Tech Stack:** Python 3 (`google-api-python-client`, `google-auth`, `google-auth-oauthlib` — all already installed), PyYAML, cron, `system/scripts/send_telegram.sh`.

## Global Constraints

- Interpreter: `/opt/hermes/venv/bin/python` (has the google libs + yaml). Tests run with it.
- Auth files: `GOOGLE_CREDENTIALS_PATH` = `/opt/data/life/martial_arts/client_secret_394269968333-iv7bmtfuepmrdmq262cgcoa1um20skb5.apps.googleusercontent.com.json`; `GOOGLE_TOKEN_PATH` = `/opt/data/life/.google_token.json`. Read from `/opt/data/.env`.
- OAuth scope: `https://www.googleapis.com/auth/calendar`.
- OS-owned events are tagged `extendedProperties.private.agentic_os = <stable key>`. The sync creates/patches/deletes ONLY events carrying this tag; untagged events are read-only.
- Busy = non-OS **timed, opaque** events only. **Exclude all-day events** (start has `date`, not `dateTime`) and events with `transparency == "transparent"`.
- Conflict policy: create non-conflicting OS events; **skip** (and delete any previously-created) conflicting ones; alert via Telegram **once per conflict key** (dedupe state at `system/state/calendar_conflicts_alerted.json`).
- Window: today 00:00 .. +14 days, in America/Edmonton.
- Logs: `system/logs/calendar_sync.log`, structured `[ts] [LEVEL] [calendar_sync] msg`.
- No writes and no Telegram in `--dry-run`.
- Times/timezone: America/Edmonton (`ZoneInfo("America/Edmonton")`).

## File Structure

- **Create** `workspace/calendar_sync/PROJECT.yaml` — `status: workspace_only`, `data_domain: calendar`.
- **Create** `workspace/calendar_sync/calendar_events.yaml` — recurring OS events config.
- **Create** `workspace/calendar_sync/event_sources.py` — config → `DesiredEvent[]` with stable keys + precedence.
- **Create** `workspace/calendar_sync/busy.py` — busy extraction (filter all-day/transparent) + overlap/conflict partition.
- **Create** `workspace/calendar_sync/google_calendar.py` — `CalendarClient` over an injected API `service` + `load_service()` auth loader.
- **Create** `workspace/calendar_sync/calendar_sync.py` — orchestrator, dedupe state, `--dry-run`, `main`.
- **Create** `workspace/calendar_sync/calendar_auth.py` — one-time OAuth bootstrap (`--setup`).
- **Create** `workspace/calendar_sync/tests/test_*.py` — unit tests.
- **Modify** root crontab — daily sync line.

---

### Task 1: Event config + expansion (`calendar_events.yaml`, `event_sources.py`)

**Files:**
- Create: `workspace/calendar_sync/calendar_events.yaml`
- Create: `workspace/calendar_sync/event_sources.py`
- Test: `workspace/calendar_sync/tests/test_event_sources.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `@dataclass DesiredEvent: key:str; title:str; start:datetime; end:datetime; category:str`
  - `load_config(path) -> list[dict]`
  - `expand(config: list[dict], window_start: date, window_end: date, tz) -> list[DesiredEvent]` — for each config entry and each matching weekday date in `[window_start, window_end)`, emit a `DesiredEvent` with key `f"{key_prefix}:{iso_date}"`; then apply precedence: if two emitted events overlap in time on the same date, drop the one with the lower `priority` (higher number = higher priority).

- [ ] **Step 1: Write the failing test**

Create `workspace/calendar_sync/tests/test_event_sources.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_event_sources.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'event_sources'`.

- [ ] **Step 3: Write minimal implementation**

Create `workspace/calendar_sync/event_sources.py`:

```python
#!/usr/bin/env python3
"""event_sources.py — expand the recurring-events config into dated DesiredEvents."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

_WD = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


@dataclass
class DesiredEvent:
    key: str
    title: str
    start: datetime
    end: datetime
    category: str


def load_config(path):
    return yaml.safe_load(Path(path).read_text())["events"]


def _overlap(a: DesiredEvent, b: DesiredEvent) -> bool:
    return a.start < b.end and b.start < a.end


def expand(config, window_start: date, window_end: date, tz):
    raw = []  # (priority, DesiredEvent)
    days = (window_end - window_start).days
    for entry in config:
        wd = _WD[entry["weekday"].lower()]
        hh, mm = map(int, entry["start"].split(":"))
        for i in range(days):
            d = window_start + timedelta(days=i)
            if d.weekday() != wd:
                continue
            start = datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz)
            end = start + timedelta(minutes=entry["duration_min"])
            ev = DesiredEvent(f"{entry['key_prefix']}:{d.isoformat()}",
                              entry["title"], start, end, entry["category"])
            raw.append((entry.get("priority", 1), ev))
    # precedence: drop a lower-priority event that overlaps a higher-priority one
    kept = []
    for prio, ev in sorted(raw, key=lambda x: -x[0]):   # highest priority first
        if any(_overlap(ev, k) for k in kept):
            continue
        kept.append(ev)
    return kept
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_event_sources.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Create the config and commit**

Create `workspace/calendar_sync/calendar_events.yaml` (seeded from `martial_arts/strength_and_conditioning/calendar_and_scheduling.md` + grocery + study drills; priority encodes the doc's Alliance>Ludus-Gi Tue/Thu rule):

```yaml
# OS-owned recurring events synced to the primary Google Calendar.
# priority: higher wins when two OS events overlap (see calendar_and_scheduling.md).
events:
  - {key_prefix: "train:ludus-nogi",   title: "Ludus Adult NoGi",   category: training, weekday: mon, start: "18:45", duration_min: 75, priority: 3}
  - {key_prefix: "train:alliance-box", title: "Alliance Boxing",     category: training, weekday: tue, start: "18:00", duration_min: 90, priority: 5}
  - {key_prefix: "train:ludus-gi",     title: "Ludus Adult Gi",      category: training, weekday: tue, start: "18:00", duration_min: 75, priority: 1}
  - {key_prefix: "train:ludus-kick",   title: "Ludus Kickboxing",    category: training, weekday: tue, start: "19:15", duration_min: 60, priority: 2}
  - {key_prefix: "train:ludus-nogi",   title: "Ludus Adult NoGi",    category: training, weekday: wed, start: "18:45", duration_min: 75, priority: 3}
  - {key_prefix: "train:alliance-box", title: "Alliance Boxing",     category: training, weekday: thu, start: "18:00", duration_min: 90, priority: 5}
  - {key_prefix: "train:ludus-gi",     title: "Ludus Adult Gi",      category: training, weekday: thu, start: "18:00", duration_min: 75, priority: 1}
  - {key_prefix: "train:ludus-wrestle",title: "Ludus NoGi Wrestling",category: training, weekday: fri, start: "18:30", duration_min: 60, priority: 3}
  - {key_prefix: "train:ludus-mma",    title: "Ludus Adult MMA",     category: training, weekday: sat, start: "12:00", duration_min: 90, priority: 3}
  - {key_prefix: "grocery",            title: "Groceries",           category: errand,   weekday: sat, start: "10:00", duration_min: 60, priority: 4}
  - {key_prefix: "study:netplus",      title: "Network+ drill",      category: study,    weekday: mon, start: "07:00", duration_min: 45, priority: 4}
  - {key_prefix: "study:secplus",      title: "Security+ drill",     category: study,    weekday: wed, start: "07:00", duration_min: 45, priority: 4}
  - {key_prefix: "study:redseal",      title: "Red Seal drill",      category: study,    weekday: fri, start: "07:00", duration_min: 45, priority: 4}
```

```bash
git add workspace/calendar_sync/event_sources.py workspace/calendar_sync/calendar_events.yaml workspace/calendar_sync/tests/test_event_sources.py
git commit -m "feat(calendar): recurring-events config + expansion with precedence"
```

---

### Task 2: Busy extraction + conflict partition (`busy.py`)

**Files:**
- Create: `workspace/calendar_sync/busy.py`
- Test: `workspace/calendar_sync/tests/test_busy.py`

**Interfaces:**
- Consumes: `event_sources.DesiredEvent`.
- Produces:
  - `busy_intervals(raw_events: list[dict]) -> list[tuple[datetime, datetime]]` — from Google API event dicts, keep only **timed, opaque** events (skip all-day = `start` has `"date"`; skip `transparency == "transparent"`); parse `start.dateTime`/`end.dateTime` to aware datetimes.
  - `partition(desired: list, busy: list[tuple]) -> tuple[list, list]` — returns `(clear, conflicting)`; a `DesiredEvent` is conflicting if it overlaps any busy interval (`a.start < b_end and b_start < a.end`).

- [ ] **Step 1: Write the failing test**

Create `workspace/calendar_sync/tests/test_busy.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_busy.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'busy'`.

- [ ] **Step 3: Write minimal implementation**

Create `workspace/calendar_sync/busy.py`:

```python
#!/usr/bin/env python3
"""busy.py — extract busy intervals from Google events and partition desired
events into clear vs conflicting."""
from datetime import datetime


def busy_intervals(raw_events):
    out = []
    for e in raw_events:
        start = e.get("start", {})
        if "dateTime" not in start:            # all-day -> not a busy block
            continue
        if e.get("transparency") == "transparent":   # marked "free"
            continue
        s = datetime.fromisoformat(start["dateTime"])
        en = datetime.fromisoformat(e["end"]["dateTime"])
        out.append((s, en))
    return out


def partition(desired, busy):
    clear, conflicting = [], []
    for d in desired:
        if any(d.start < b_end and b_start < d.end for b_start, b_end in busy):
            conflicting.append(d)
        else:
            clear.append(d)
    return clear, conflicting
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_busy.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add workspace/calendar_sync/busy.py workspace/calendar_sync/tests/test_busy.py
git commit -m "feat(calendar): busy extraction (skip all-day/free) + conflict partition"
```

---

### Task 3: Calendar client over an injected service (`google_calendar.py`)

**Files:**
- Create: `workspace/calendar_sync/google_calendar.py`
- Test: `workspace/calendar_sync/tests/test_google_calendar.py`

**Interfaces:**
- Consumes: `event_sources.DesiredEvent`.
- Produces:
  - `class CalendarClient(service, tz)`:
    - `list_all_calendar_ids() -> list[str]`
    - `list_busy_raw(time_min, time_max) -> list[dict]` — raw events across all calendars (caller passes to `busy.busy_intervals`).
    - `list_owned(time_min, time_max) -> dict[str, dict]` — primary-calendar events tagged `agentic_os`, keyed by that tag value.
    - `to_google_event(d: DesiredEvent) -> dict` — body with `summary`, `start/end.dateTime` (RFC3339), `extendedProperties.private.agentic_os = d.key`, `transparency:"opaque"`.
    - `create(d) -> None` / `patch(event_id, d) -> None` / `delete(event_id) -> None`.
  - `load_service(creds_path, token_path, scopes) -> service` — builds the Calendar API service from a valid token; raises `CalendarAuthError` if token missing/invalid.
  - `class CalendarAuthError(Exception)`

**Note for implementer:** `CalendarClient` takes an already-built `service` (a googleapiclient resource) so all its logic is unit-tested with a hand-written fake exposing `.events()` / `.calendarList()` chains. `load_service` (real auth) is exercised only in live verification (Task 6), not unit tests.

- [ ] **Step 1: Write the failing test**

Create `workspace/calendar_sync/tests/test_google_calendar.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_google_calendar.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'google_calendar'`.

- [ ] **Step 3: Write minimal implementation**

Create `workspace/calendar_sync/google_calendar.py`:

```python
#!/usr/bin/env python3
"""google_calendar.py — thin Google Calendar client + auth loader."""
import os


class CalendarAuthError(Exception):
    pass


class CalendarClient:
    """Wraps a googleapiclient Calendar `service`. All methods that mutate the
    calendar act ONLY on events tagged extendedProperties.private.agentic_os."""

    OWNER_PROP = "agentic_os"

    def __init__(self, service, tz, calendar_id="primary"):
        self.service = service
        self.tz = tz
        self.calendar_id = calendar_id

    def list_all_calendar_ids(self):
        res = self.service.calendarList().list().execute()
        return [c["id"] for c in res.get("items", [])]

    def list_busy_raw(self, time_min, time_max):
        out = []
        for cid in self.list_all_calendar_ids():
            res = self.service.events().list(
                calendarId=cid, timeMin=time_min, timeMax=time_max,
                singleEvents=True, orderBy="startTime").execute()
            out.extend(res.get("items", []))
        return out

    def list_owned(self, time_min, time_max):
        res = self.service.events().list(
            calendarId=self.calendar_id, timeMin=time_min, timeMax=time_max,
            singleEvents=True,
            privateExtendedProperty=f"{self.OWNER_PROP}=*").execute()
        owned = {}
        for e in res.get("items", []):
            key = e.get("extendedProperties", {}).get("private", {}).get(self.OWNER_PROP)
            if key:
                owned[key] = e
        return owned

    def to_google_event(self, d):
        return {
            "summary": d.title,
            "start": {"dateTime": d.start.isoformat(), "timeZone": str(self.tz)},
            "end": {"dateTime": d.end.isoformat(), "timeZone": str(self.tz)},
            "transparency": "opaque",
            "extendedProperties": {"private": {self.OWNER_PROP: d.key}},
        }

    def create(self, d):
        self.service.events().insert(
            calendarId=self.calendar_id, body=self.to_google_event(d)).execute()

    def patch(self, event_id, d):
        self.service.events().patch(
            calendarId=self.calendar_id, eventId=event_id,
            body=self.to_google_event(d)).execute()

    def delete(self, event_id):
        self.service.events().delete(
            calendarId=self.calendar_id, eventId=event_id).execute()


def load_service(creds_path, token_path, scopes):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    if not os.path.exists(token_path):
        raise CalendarAuthError(
            f"no token at {token_path} — run calendar_auth.py --setup")
    creds = Credentials.from_authorized_user_file(token_path, scopes)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(token_path, "w") as f:
                f.write(creds.to_json())
        else:
            raise CalendarAuthError("token invalid and not refreshable — re-run --setup")
    return build("calendar", "v3", credentials=creds, cache_discovery=False)
```

**Note:** `list_owned`'s test uses a fake whose `.list(**kw)` ignores `privateExtendedProperty` and returns all items, so the tag-keying + untagged-skip logic is what's under test.

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_google_calendar.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add workspace/calendar_sync/google_calendar.py workspace/calendar_sync/tests/test_google_calendar.py
git commit -m "feat(calendar): calendar client (owner-tagged CRUD) + auth loader"
```

---

### Task 4: Orchestrator + reconciliation + alert dedupe (`calendar_sync.py`)

**Files:**
- Create: `workspace/calendar_sync/calendar_sync.py`
- Test: `workspace/calendar_sync/tests/test_calendar_sync.py`

**Interfaces:**
- Consumes: `event_sources`, `busy`, `google_calendar.CalendarClient`.
- Produces:
  - `reconcile(client, clear, conflicting, dry_run) -> dict` — with `owned = client.list_owned(...)`: create desired-clear keys not owned; patch owned keys still desired-clear; delete owned keys that are now conflicting or no longer desired. Returns `{"created":[keys],"patched":[keys],"deleted":[keys]}`. No writes if `dry_run`.
  - `new_conflicts(conflicting_keys: set, state_path) -> list[str]` — returns keys not already in the persisted alerted-set; writes the current conflicting set back (unless caller is dry-run — caller passes a throwaway path).
  - `main(argv=None) -> int`

**Note for implementer:** inject `client`, `time_min`, `time_max` into `reconcile` so it's testable with the Task-3 fake. `main` wires real `load_service` + window + `send_telegram.sh`; unit tests cover `reconcile` and `new_conflicts` only.

- [ ] **Step 1: Write the failing test**

Create `workspace/calendar_sync/tests/test_calendar_sync.py`:

```python
import os, sys, json, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "calendar_sync"))
import calendar_sync as cs  # noqa: E402
import event_sources as es  # noqa: E402

TZ = ZoneInfo("America/Edmonton")

def _d(key):
    return es.DesiredEvent(key, "T", datetime(2026,7,25,10,0,tzinfo=TZ),
                           datetime(2026,7,25,11,0,tzinfo=TZ), "x")

class _RecordingClient:
    def __init__(self, owned): self._owned = owned; self.created=[]; self.patched=[]; self.deleted=[]
    def list_owned(self, a, b): return self._owned
    def create(self, d): self.created.append(d.key)
    def patch(self, eid, d): self.patched.append(d.key)
    def delete(self, eid): self.deleted.append(eid)

def test_reconcile_creates_patches_deletes():
    owned = {"keep:1": {"id": "e_keep"}, "stale:1": {"id": "e_stale"}}
    client = _RecordingClient(owned)
    clear = [_d("new:1"), _d("keep:1")]        # new -> create, keep -> patch
    conflicting = []                            # stale:1 not desired -> delete
    res = cs.reconcile(client, clear, conflicting, "t0", "t1", dry_run=False)
    assert res["created"] == ["new:1"]
    assert res["patched"] == ["keep:1"]
    assert client.deleted == ["e_stale"]

def test_reconcile_deletes_now_conflicting_owned():
    owned = {"c:1": {"id": "e_c"}}
    client = _RecordingClient(owned)
    res = cs.reconcile(client, [], [_d("c:1")], "t0", "t1", dry_run=False)
    assert client.deleted == ["e_c"]           # was created, now conflicts

def test_dry_run_writes_nothing():
    client = _RecordingClient({"stale:1": {"id": "e"}})
    cs.reconcile(client, [_d("new:1")], [], "t0", "t1", dry_run=True)
    assert client.created == [] and client.deleted == []

def test_new_conflicts_dedupe():
    p = str(Path(tempfile.mkdtemp()) / "state.json")
    assert cs.new_conflicts({"a", "b"}, p) == sorted(["a", "b"])
    assert cs.new_conflicts({"a", "b"}, p) == []          # already alerted
    assert cs.new_conflicts({"a", "b", "c"}, p) == ["c"]  # only the new one
    assert cs.new_conflicts({"a"}, p) == []               # b,c cleared; a still known
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/test_calendar_sync.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'calendar_sync'`.

- [ ] **Step 3: Write minimal implementation**

Create `workspace/calendar_sync/calendar_sync.py`:

```python
#!/usr/bin/env python3
"""calendar_sync.py — reconcile OS events onto the primary calendar and alert conflicts."""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import event_sources as es
import busy as busymod
import google_calendar as gc

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
TZ = ZoneInfo("America/Edmonton")
CONFIG_PATH = Path(__file__).parent / "calendar_events.yaml"
STATE_PATH = OS_ROOT / "system" / "state" / "calendar_conflicts_alerted.json"
LOG_FILE = OS_ROOT / "system" / "logs" / "calendar_sync.log"
SEND_TELEGRAM = OS_ROOT / "system" / "scripts" / "send_telegram.sh"
SCOPES = ["https://www.googleapis.com/auth/calendar"]
WINDOW_DAYS = 14


def log(msg, level="INFO"):
    line = f"[{datetime.now(TZ).strftime('%Y-%m-%dT%H:%M:%S')}] [{level}] [calendar_sync] {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def reconcile(client, clear, conflicting, time_min, time_max, dry_run):
    owned = client.list_owned(time_min, time_max)
    desired_keys = {d.key for d in clear}
    conflicting_keys = {d.key for d in conflicting}
    result = {"created": [], "patched": [], "deleted": []}
    for d in clear:
        if d.key in owned:
            result["patched"].append(d.key)
            if not dry_run:
                client.patch(owned[d.key]["id"], d)
        else:
            result["created"].append(d.key)
            if not dry_run:
                client.create(d)
    for key, ev in owned.items():
        if key not in desired_keys:            # undesired or now-conflicting
            result["deleted"].append(key)
            if not dry_run:
                client.delete(ev["id"])
    return result


def new_conflicts(conflicting_keys, state_path):
    p = Path(state_path)
    known = set()
    if p.exists():
        try:
            known = set(json.loads(p.read_text()))
        except (ValueError, OSError):
            known = set()
    fresh = sorted(conflicting_keys - known)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(sorted(conflicting_keys)))
    return fresh


def _send_telegram(text):
    subprocess.run(["bash", str(SEND_TELEGRAM), text], capture_output=True, text=True, timeout=60)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    now = datetime.now(TZ)
    window_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    window_end = window_start + timedelta(days=WINDOW_DAYS)
    time_min = window_start.isoformat()
    time_max = window_end.isoformat()

    config = es.load_config(CONFIG_PATH)
    desired = es.expand(config, window_start.date(), window_end.date(), TZ)

    try:
        service = gc.load_service(
            os.environ["GOOGLE_CREDENTIALS_PATH"], os.environ["GOOGLE_TOKEN_PATH"], SCOPES)
    except (gc.CalendarAuthError, KeyError) as e:
        log(f"auth unavailable: {e}", "ERROR")
        if not args.dry_run:
            _send_telegram(f"📅 Calendar sync needs auth: {e}")
        return 1

    client = gc.CalendarClient(service, TZ)
    raw = client.list_busy_raw(time_min, time_max)
    busy_intervals = busymod.busy_intervals(
        [e for e in raw if not e.get("extendedProperties", {}).get("private", {}).get("agentic_os")])
    clear, conflicting = busymod.partition(desired, busy_intervals)

    res = reconcile(client, clear, conflicting, time_min, time_max, args.dry_run)
    state = STATE_PATH if not args.dry_run else Path("/tmp/cal_dryrun_state.json")
    fresh = new_conflicts({d.key for d in conflicting}, state)

    log(f"created={len(res['created'])} patched={len(res['patched'])} "
        f"deleted={len(res['deleted'])} conflicts={len(conflicting)} new_alerts={len(fresh)}"
        + (" (dry-run)" if args.dry_run else ""))

    if args.dry_run:
        for kind in ("created", "patched", "deleted"):
            for k in res[kind]:
                print(f"  {kind}: {k}")
        for d in conflicting:
            print(f"  conflict: {d.key} ({d.title} {d.start:%a %H:%M})")
        return 0

    if fresh:
        by_key = {d.key: d for d in conflicting}
        lines = ["📅 Calendar conflicts (held, not booked):"]
        lines += [f"• {by_key[k].title} — {by_key[k].start:%a %b %d %H:%M}" for k in fresh]
        _send_telegram("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/ -v`
Expected: PASS (all Tasks 1–4 tests).

- [ ] **Step 5: Commit**

```bash
git add workspace/calendar_sync/calendar_sync.py workspace/calendar_sync/tests/test_calendar_sync.py
git commit -m "feat(calendar): reconcile orchestrator + conflict alert dedupe"
```

---

### Task 5: OAuth bootstrap script (`calendar_auth.py`)

**Files:**
- Create: `workspace/calendar_sync/calendar_auth.py`
- Create: `workspace/calendar_sync/PROJECT.yaml`

**Interfaces:**
- Consumes: `GOOGLE_CREDENTIALS_PATH`, `GOOGLE_TOKEN_PATH`, scopes.
- Produces: a runnable `--setup` that mints the token (headless-friendly).

**Note for implementer:** this is a one-time interactive script; it is not unit-tested. It must work headless (the box is a VPS). Use `InstalledAppFlow.run_local_server(port=8765, open_browser=False)` and print SSH-tunnel instructions, since the server has no local browser.

- [ ] **Step 1: Write the script**

Create `workspace/calendar_sync/calendar_auth.py`:

```python
#!/usr/bin/env python3
"""calendar_auth.py --setup — one-time Google Calendar OAuth bootstrap.

Headless: run_local_server binds a port on the VPS; from your laptop run
  ssh -L 8765:localhost:8765 <vps>
then open the printed URL locally to authorize. Token is written to
GOOGLE_TOKEN_PATH.
"""
import argparse
import os
import sys
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def setup():
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds_path = os.environ["GOOGLE_CREDENTIALS_PATH"]
    token_path = os.environ["GOOGLE_TOKEN_PATH"]
    if not os.path.exists(creds_path):
        print(f"ERROR: client_secret not found at {creds_path}\n"
              "Download it from Google Cloud Console (OAuth Desktop client) and place it there.")
        return 1
    Path(token_path).parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
    print("Authorize in a browser. If on the VPS, first run from your laptop:\n"
          "  ssh -L 8765:localhost:8765 <this-vps>\n"
          "then open the URL below on your laptop.\n")
    creds = flow.run_local_server(port=8765, open_browser=False)
    with open(token_path, "w") as f:
        f.write(creds.to_json())
    print(f"OK — token written to {token_path}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", action="store_true", required=True)
    ap.parse_args()
    sys.exit(setup())
```

- [ ] **Step 2: Create PROJECT.yaml**

Create `workspace/calendar_sync/PROJECT.yaml`:

```yaml
name: calendar_sync
data_domain: calendar
status: workspace_only
```

- [ ] **Step 3: Sanity-check the script imports (no auth yet)**

```bash
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python -c "import sys; sys.path.insert(0,'workspace/calendar_sync'); import calendar_auth; print('import OK')"
```
Expected: `import OK` (real `--setup` is run by the user in Task 6 after placing the client_secret).

- [ ] **Step 4: Commit**

```bash
git add workspace/calendar_sync/calendar_auth.py workspace/calendar_sync/PROJECT.yaml
git commit -m "feat(calendar): headless OAuth bootstrap + project registration"
```

---

### Task 6: Cron wiring + live verification (gated on user OAuth)

**Files:**
- Modify: root crontab

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces: a daily cron entry; a verified live sync.

- [ ] **Step 1: Full unit suite green**

```bash
cd /opt/data/agentic-os-root
/opt/hermes/venv/bin/python -m pytest workspace/calendar_sync/tests/ -v
```
Expected: all tests PASS.

- [ ] **Step 2: Add the daily cron line**

```bash
crontab -l > /tmp/cron.bak.cal
crontab -l | grep -v "calendar_sync.py" > /tmp/cron.new
cat >> /tmp/cron.new <<'EOF'
# ── Calendar sync: OS events -> primary Google Calendar, daily 05:00 ─────────
0 5 * * * /opt/hermes/venv/bin/python /opt/data/agentic-os-root/workspace/calendar_sync/calendar_sync.py >> /opt/data/agentic-os-root/system/logs/calendar_sync.log 2>&1
EOF
crontab /tmp/cron.new
crontab -l | grep calendar_sync
```
Expected: one `calendar_sync.py` line at `0 5 * * *`.

- [ ] **Step 3: USER STEP — OAuth (blocking for live verify)**

The user places the `client_secret` JSON at `GOOGLE_CREDENTIALS_PATH` and runs:
```bash
set -a; source /opt/data/.env; set +a
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python workspace/calendar_sync/calendar_auth.py --setup
```
(with the SSH tunnel per the script's instructions). Confirm the token file now exists at `GOOGLE_TOKEN_PATH`.

- [ ] **Step 4: Live dry-run, then real run**

```bash
cd /opt/data/agentic-os-root
set -a; source /opt/data/.env; set +a
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python workspace/calendar_sync/calendar_sync.py --dry-run
```
Expected: prints a create/patch/delete/conflict plan, no writes. Then:
```bash
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python workspace/calendar_sync/calendar_sync.py
```
Expected: the OS events appear on the primary calendar (verify in Google Calendar); a second run reports `created=0 patched=N` (idempotent). Add a manual event overlapping one OS event → next run holds it and sends a Telegram conflict alert.

- [ ] **Step 5: Commit**

```bash
git commit --allow-empty -m "chore(calendar): schedule daily sync 05:00 (crontab, out-of-repo); live-verified"
```

---

## Self-Review

**Spec coverage:**
- Google client (auth + owner-tagged CRUD) → Task 3. ✓
- OAuth bootstrap (headless) → Task 5. ✓
- Config-driven events (training grid + grocery + drills, precedence) → Task 1. ✓
- Read busy across all calendars, skip all-day/free → Task 2 (`busy_intervals`) + Task 4 (`list_busy_raw`). ✓
- Write to primary, OS-owned only, idempotent reconcile → Task 3 + Task 4 (`reconcile`). ✓
- Conflict = skip + alert; dedupe → Task 4 (`partition` usage + `new_conflicts`). ✓
- Daily cron / window / logs → Task 4 `main` + Task 6 cron. ✓
- `--dry-run` no writes/no telegram → Task 4 `main`. ✓
- Never touch untagged events → Task 3 (`list_owned` filters by tag; create/patch/delete only owned) + Task 4 reconcile deletes only owned ids. ✓

**Placeholder scan:** No TBD/TODO; every code step has full code. Task 5 auth + Task 6 live steps are inherently manual/user-gated and marked as such. ✓

**Type consistency:** `DesiredEvent(key,title,start,end,category)` consistent across Tasks 1–4. `reconcile(client, clear, conflicting, time_min, time_max, dry_run)->dict` matches its test. `new_conflicts(set, path)->list` matches test. `CalendarClient` method names (`list_owned/create/patch/delete/list_busy_raw/to_google_event`) consistent between Task 3 and Task 4 usage. ✓
