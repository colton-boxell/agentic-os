#!/usr/bin/env python3
"""check_chinook_pending_approval.py — catches the one Chinook Brief failure
mode nothing else watches: a post gets generated (chinook_daily.sh writes
queue/<date>.json) but never gets a human "approve chinook" reply in
Telegram. Nothing crashes, nothing errors, so devops.medic's runtime-failure
sweep (events.jsonl run_end/outcome=error) has no signal to catch — the
pipeline just stalls silently at the approval gate. This is exactly the
"stalling silently between built and running end-to-end" failure mode
GOAL.md names.

A post that's approved but not yet posted is NOT flagged here — that path
already crashes loudly into events.jsonl (chinook_publish.sh) when it fails,
which devops.medic already watches. This script only covers the
never-approved case.

Self-clearing, same pattern as check_linkedin_token_expiry.py: once Colton
approves (or the post ages out and gets superseded), the next run's queue
scan no longer finds it and the flag clears on its own.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

OS_ROOT = Path(__file__).resolve().parents[2]
QUEUE_DIR = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
             / "social_media" / "queue")
FLAG_PATH = OS_ROOT / "data" / "vera" / "chinook_pending_approval_flag"
EDMONTON = ZoneInfo("America/Edmonton")
WARN_HOURS = 24  # gives Colton a full day (past the 06:45 Telegram brief) before nagging


def pending_queue_files() -> list[Path]:
    """Queue files older than WARN_HOURS with no .approved and no .posted
    sibling — i.e. generated, surfaced, and never acted on."""
    if not QUEUE_DIR.is_dir():
        return []
    now = datetime.now(EDMONTON)
    stale = []
    for f in sorted(QUEUE_DIR.glob("*.json")):
        approved = f.with_suffix(".approved")
        posted = f.with_suffix(".posted")
        if approved.exists() or posted.exists():
            continue
        age_hours = (now - datetime.fromtimestamp(f.stat().st_mtime, tz=EDMONTON)).total_seconds() / 3600
        if age_hours >= WARN_HOURS:
            stale.append(f)
    return stale


def main() -> int:
    stale = pending_queue_files()
    FLAG_PATH.parent.mkdir(parents=True, exist_ok=True)

    if stale:
        names = ", ".join(f.stem for f in stale)
        FLAG_PATH.write_text(
            f"Chinook Brief post(s) queued {WARN_HOURS}h+ with no approve/reject reply: "
            f"{names}. Reply 'approve chinook' in Telegram, or the content ages out unposted."
        )
        print(f"[check_chinook_pending_approval] {len(stale)} stale unapproved: {names}")
    elif FLAG_PATH.exists():
        FLAG_PATH.unlink()
        print("[check_chinook_pending_approval] no stale unapproved posts — cleared flag")
    else:
        print("[check_chinook_pending_approval] OK — nothing pending approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
