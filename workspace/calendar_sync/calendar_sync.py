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
