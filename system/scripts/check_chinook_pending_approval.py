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
ARCHIVE_DAYS = 7  # never-approved posts older than this are moved to queue/archive/
ARCHIVE_DIR = QUEUE_DIR / "archive"


def archive_entry(stem: str, reason: str) -> list[str]:
    """Move every queue/<stem>.* file into queue/archive/ and leave a
    <stem>.<reason> marker there (reason: "expired" or "discarded"). Returns
    the moved file names. Nothing is deleted, so an archived post can be
    restored by moving its files back."""
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    moved = []
    for f in sorted(QUEUE_DIR.glob(f"{stem}.*")):
        if f.is_file():
            f.rename(ARCHIVE_DIR / f.name)
            moved.append(f.name)
    if moved:
        (ARCHIVE_DIR / f"{stem}.{reason}").touch()
    return moved


def archive_expired() -> list[str]:
    """Archive queue entries with no .approved/.posted sibling that are
    ARCHIVE_DAYS+ old. Approved-but-unposted entries are left alone — that
    path is chinook_publish.sh's to finish or fail loudly."""
    if not QUEUE_DIR.is_dir():
        return []
    now = datetime.now(EDMONTON)
    expired = []
    for f in sorted(QUEUE_DIR.glob("*.json")):
        if f.with_suffix(".approved").exists() or f.with_suffix(".posted").exists():
            continue
        age = now - datetime.fromtimestamp(f.stat().st_mtime, tz=EDMONTON)
        if age >= timedelta(days=ARCHIVE_DAYS) and archive_entry(f.stem, "expired"):
            expired.append(f.stem)
    return expired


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
    expired = archive_expired()
    if expired:
        print(f"[check_chinook_pending_approval] archived {len(expired)} expired "
              f"(never approved, {ARCHIVE_DAYS}d+): {', '.join(expired)}")
    stale = pending_queue_files()
    FLAG_PATH.parent.mkdir(parents=True, exist_ok=True)

    if stale:
        names = ", ".join(f.stem for f in stale)
        FLAG_PATH.write_text(
            f"Chinook Brief post(s) queued {WARN_HOURS}h+ with no approve/reject reply: "
            f"{names}. Reply 'approve chinook' or 'discard chinook' in Telegram; "
            f"unanswered posts are archived after {ARCHIVE_DAYS} days."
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
