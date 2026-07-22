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
