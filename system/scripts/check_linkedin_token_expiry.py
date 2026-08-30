#!/usr/bin/env python3
"""check_linkedin_token_expiry.py — Session 12: LinkedIn's self-serve
w_member_social access token expires every 60 days with no silent refresh
(workspace/legal/compliance_notes/2026-08-20_linkedin_api_tos.md, flag #6).
Left unattended, the Chinook Brief pipeline would silently stop posting to
LinkedIn once it expires.

Reads Postiz's own Integration.tokenExpiration (ground truth — Postiz
already computes and stores the real expiry) and writes a Vera wake-flag
when the token is within WARN_DAYS of expiring. Self-clearing: once Colton
reconnects (tokenExpiration moves back out past WARN_DAYS), the next run
deletes the flag and the daily Telegram nag stops on its own — see
rules.yaml's chinook_linkedin_token_expiring (flag_newer_than_state).
"""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

OS_ROOT = Path(__file__).resolve().parents[2]
FLAG_PATH = OS_ROOT / "data" / "vera" / "chinook_linkedin_token_expiry_flag"
WARN_DAYS = 7
RECONNECT_URL = "https://postiz.srv1698338.hstgr.cloud/launches"

PSQL_CMD = [
    "psql", "-U", "postiz-user", "-h", "127.0.0.1", "-d", "postiz-db-local",
    "-t", "-A", "-c",
    "select \"tokenExpiration\" from \"Integration\" "
    "where \"providerIdentifier\"='linkedin' and \"deletedAt\" is null "
    "order by \"createdAt\" desc limit 1;",
]


def fetch_token_expiration() -> datetime | None:
    result = subprocess.run(
        PSQL_CMD, capture_output=True, text=True, timeout=30,
        env={**os.environ, "PGPASSWORD": "postiz-password"},
    )
    if result.returncode != 0:
        print(f"[check_linkedin_token] psql failed: {result.stderr.strip()}", file=sys.stderr)
        return None
    raw = result.stdout.strip()
    if not raw:
        print("[check_linkedin_token] no linkedin Integration row found", file=sys.stderr)
        return None
    return datetime.strptime(raw.split(".")[0], "%Y-%m-%d %H:%M:%S")


def main() -> int:
    expiration = fetch_token_expiration()
    if expiration is None:
        return 0  # DB hiccup or genuinely disconnected — don't false-trigger on a query failure

    days_left = (expiration - datetime.now()).total_seconds() / 86400
    FLAG_PATH.parent.mkdir(parents=True, exist_ok=True)

    if days_left <= WARN_DAYS:
        FLAG_PATH.write_text(
            f"LinkedIn token expires {expiration.date()} ({days_left:.1f} days left). "
            f"Reconnect: {RECONNECT_URL}"
        )
        print(f"[check_linkedin_token] {days_left:.1f} days left — wrote {FLAG_PATH}")
    elif FLAG_PATH.exists():
        FLAG_PATH.unlink()
        print(f"[check_linkedin_token] {days_left:.1f} days left — reconnected, cleared flag")
    else:
        print(f"[check_linkedin_token] {days_left:.1f} days left — OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
