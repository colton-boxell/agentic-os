#!/usr/bin/env python3
"""Credential roadmap status engine.

Pure function of (ROADMAP.yaml, date) -> status buckets. No network, no
inference. Consumers: daily_brief.sh (--format text, Task 2) and the
Mercurial bridge (--format json).
"""
import argparse
import json
import sys
from datetime import date as date_cls, timedelta
from pathlib import Path

import yaml

CRED_DIR = Path(__file__).resolve().parent.parent / "credentials"
DEFAULT_ROADMAP = CRED_DIR / "ROADMAP.yaml"

PHASE_NAMES = {
    "apprentice": "Apprenticeship",
    "red_seal_prep": "Red Seal prep",
    "post_red_seal": "Post-Red Seal stacking",
    "contracting": "Contracting",
}
VALID_STATUS = {"pending", "open", "in_progress", "done", "skipped"}


def load_roadmap(path):
    try:
        data = yaml.safe_load(Path(path).read_text())
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot load roadmap: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("milestones"), list):
        raise ValueError("roadmap must be a mapping with a 'milestones' list")
    seen = set()
    for m in data["milestones"]:
        if not isinstance(m, dict):
            raise ValueError(f"milestone is not a mapping: {m!r}")
        for field in ("id", "name", "phase", "status"):
            if not m.get(field):
                raise ValueError(f"milestone missing '{field}': {m!r}")
        if m["status"] not in VALID_STATUS:
            raise ValueError(f"{m['id']}: invalid status {m['status']!r}")
        if m["phase"] not in PHASE_NAMES:
            raise ValueError(f"{m['id']}: invalid phase {m['phase']!r}")
        if m["id"] in seen:
            raise ValueError(f"duplicate milestone id {m['id']}")
        seen.add(m["id"])
    return data["milestones"]


def _brief(m):
    return {
        "id": m["id"],
        "name": m["name"],
        "phase": m["phase"],
        "status": m["status"],
        "bank": m.get("bank"),
        "window_start": str(m["window_start"]) if m.get("window_start") else None,
        "target": str(m["target"]) if m.get("target") else None,
        "actions": m.get("actions", []),
        "notes": m.get("notes", ""),
    }


def _phase_line(milestones, today):
    cands = [m for m in milestones
             if m["status"] not in ("done", "skipped") and m.get("target")]
    if not cands:
        return "Phase: roadmap complete"
    nxt = min(cands, key=lambda m: m["target"])
    days = (nxt["target"] - today).days
    when = f"in {days} days" if days >= 0 else f"{-days} days overdue"
    return f"Phase: {PHASE_NAMES[nxt['phase']]} — {nxt['name']} target {when}"


def compute_status(milestones, today):
    done_ids = {m["id"] for m in milestones if m["status"] == "done"}
    known = {m["id"] for m in milestones}
    horizon = today + timedelta(days=30)
    st = {"generated": str(today), "phase_line": _phase_line(milestones, today),
          "open_now": [], "upcoming_30d": [], "in_progress": [],
          "scheduled": [], "backlog": [], "done": [], "warnings": []}
    for m in milestones:
        unknown = [p for p in m.get("prerequisites", []) if p not in known]
        if unknown:
            st["warnings"].append(f"{m['id']}: unknown prerequisites {unknown}")
        if m["status"] == "done":
            st["done"].append(_brief(m))
            continue
        if m["status"] == "skipped":
            continue
        if m["status"] == "in_progress":
            st["in_progress"].append(_brief(m))
            continue
        ws = m.get("window_start")
        prereqs_met = all(p in done_ids for p in m.get("prerequisites", []))
        if ws is None or not prereqs_met:
            st["backlog"].append(_brief(m))
        elif ws <= today:
            st["open_now"].append(_brief(m))
        elif ws <= horizon:
            st["upcoming_30d"].append(_brief(m))
        else:
            st["scheduled"].append(_brief(m))
    return st


DEFAULT_STATE = CRED_DIR / ".nudge_state.json"


def render_text(status, announced, today):
    lines = [status["phase_line"]]
    newly = []
    for m in status["open_now"]:
        if m["id"] in announced:
            lines.append(f"• Open: {m['name']}")
        else:
            newly.append(m["id"])
            lines.append(f"🔔 Window OPEN: {m['name']}")
            for a in m["actions"][:2]:
                lines.append(f"   → {a}")
    for m in status["in_progress"]:
        lines.append(f"▶ In progress: {m['name']}")
    if today.weekday() == 0:  # Monday: weekly heads-up, otherwise silent
        for m in status["upcoming_30d"]:
            lines.append(f"⏳ Opens {m['window_start']}: {m['name']}")
    for w in status["warnings"]:
        lines.append(f"⚠️ {w}")
    return "\n".join(lines), newly


def _load_state(path):
    try:
        return set(json.loads(Path(path).read_text()).get("announced", []))
    except (OSError, ValueError):
        return set()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--roadmap", default=str(DEFAULT_ROADMAP))
    ap.add_argument("--date", default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--format", choices=["json", "text"], default="json")
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--mark-nudged", action="store_true")
    args = ap.parse_args(argv)
    today = date_cls.fromisoformat(args.date) if args.date else date_cls.today()
    try:
        milestones = load_roadmap(args.roadmap)
    except ValueError as exc:
        print(f"roadmap_status: {exc}", file=sys.stderr)
        return 1
    status = compute_status(milestones, today)
    if args.format == "json":
        print(json.dumps(status, indent=1))
        return 0
    announced = _load_state(args.state)
    text, newly = render_text(status, announced, today)
    print(text)
    if args.mark_nudged and newly:
        Path(args.state).write_text(
            json.dumps({"announced": sorted(announced | set(newly))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
