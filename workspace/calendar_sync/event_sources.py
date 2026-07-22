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
