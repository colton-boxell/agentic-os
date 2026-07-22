#!/usr/bin/env python3
"""
telegram_poll.py — Poll Telegram for board gateway replies.

Calls getUpdates, scans messages for "approve <id>" / "no <id>" commands,
and feeds each match to board_gateway.sh --reply. Stores the update offset
in system/vera/telegram_poll_offset so updates are never processed twice.

Runs every 5 min via cron. Safe to call concurrently (flock guard).
Logs to system/logs/telegram_poll.log.
"""

import fcntl
import json
import os
import re
import subprocess
import sys
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", Path(__file__).parent.parent.parent))
OFFSET_FILE = OS_ROOT / "system" / "vera" / "telegram_poll_offset"
LOG_FILE = OS_ROOT / "system" / "logs" / "telegram_poll.log"
LOCK_FILE = OS_ROOT / "system" / "locks" / "telegram_poll.lock"
BOARD_GW = OS_ROOT / "system" / "scripts" / "board_gateway.sh"
API_TIMEOUT = 20
ALLOWED_USERS_KEY = "TELEGRAM_ALLOWED_USERS"
CHAT_ID_KEYS = ("TELEGRAM_HOME_CHANNEL", "TELEGRAM_CHAT_ID", "TELEGRAM_ALLOWED_USERS")

_log_fh = None


def ts():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def log(msg, level="INFO"):
    line = f"[{ts()}] [{level}] [telegram_poll] {msg}"
    print(line)
    if _log_fh:
        _log_fh.write(line + "\n")
        _log_fh.flush()


def load_env():
    for path in (
        Path("/opt/data/home/.claude/channels/telegram/.env"),
        Path("/opt/data/.env"),
        OS_ROOT / ".env",
    ):
        if path.is_file():
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, _, v = line.partition("=")
                        os.environ.setdefault(k.strip(), v.strip())


def get_token():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        log("TELEGRAM_BOT_TOKEN not set — aborting", "ERROR")
        sys.exit(1)
    return token


def allowed_user_ids():
    """Return (ids: set[int], configured: bool).

    configured=True means at least one CHAT_ID_KEYS env var was non-empty,
    even if none of the values parsed to a valid integer.
    configured=False means every env var was absent or blank — allowlist not
    set up at all, and we must fail closed.
    """
    configured = False
    ids = set()
    for k in CHAT_ID_KEYS:
        raw = os.environ.get(k, "").strip()
        if raw:
            configured = True
            for part in re.split(r"[,\s]+", raw):
                part = part.strip()
                if part.lstrip("-").isdigit():
                    ids.add(int(part))
    return ids, configured


def api_get(token, method, params=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"{url}?{qs}"
    req = urllib.request.Request(url, headers={"User-Agent": "agentic-os/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=API_TIMEOUT) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        log(f"HTTP {e.code} on {method}: {e.read().decode(errors='replace')}", "ERROR")
        return None
    except Exception as e:
        log(f"{method} failed: {e}", "ERROR")
        return None


def read_offset():
    if OFFSET_FILE.is_file():
        try:
            return int(OFFSET_FILE.read_text().strip())
        except ValueError:
            pass
    return 0


def write_offset(offset):
    OFFSET_FILE.parent.mkdir(parents=True, exist_ok=True)
    OFFSET_FILE.write_text(str(offset))


REPLY_RE = re.compile(r"\b(approve|no)\s+([\w-]+)\b", re.IGNORECASE)


def process_updates(token, updates, allowed, configured):
    """Process a batch of Telegram updates, applying the allowlist gate.

    Fail-closed semantics:
    - configured=False → no allowlist env var was set at all; log ERROR and
      process zero messages (still advances the offset via caller).
    - configured=True  → only messages from senders in `allowed` are processed;
      everything else is silently skipped.
    """
    if not configured:
        log(
            "no TELEGRAM allowlist configured — refusing all board replies",
            "ERROR",
        )
        return 0

    processed = 0
    for upd in updates:
        msg = upd.get("message") or upd.get("edited_message")
        if not msg:
            continue
        sender = msg.get("from", {}).get("id")
        if sender not in allowed:
            log(f"ignoring message from unknown user {sender}")
            continue
        text = msg.get("text", "").strip()
        for m in REPLY_RE.finditer(text):
            cmd = f"{m.group(1).lower()} {m.group(2)}"
            log(f"reply received: '{cmd}' from user {sender}")
            try:
                result = subprocess.run(
                    ["bash", str(BOARD_GW), "--reply", cmd],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env={**os.environ, "OS_ROOT": str(OS_ROOT)},
                )
                if result.returncode == 0:
                    log(f"board_gateway processed: {cmd}")
                    processed += 1
                else:
                    log(f"board_gateway error for '{cmd}': {result.stderr.strip()}", "ERROR")
            except subprocess.TimeoutExpired:
                log(f"board_gateway timed out for '{cmd}'", "ERROR")
            except Exception as e:
                log(f"board_gateway call failed for '{cmd}': {e}", "ERROR")
    return processed


def main():
    global _log_fh

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)

    try:
        _log_fh = open(LOG_FILE, "a")
    except OSError:
        pass

    # single-instance guard
    lock_fd = open(LOCK_FILE, "w")
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another instance running — skipping", "WARN")
        return 0

    load_env()
    token = get_token()
    allowed, configured = allowed_user_ids()
    if configured:
        log(f"allowlist: {len(allowed)} user id(s)")
    else:
        log("allowlist: NOT CONFIGURED — all board replies will be refused", "WARN")
    offset = read_offset()

    params = {"limit": "50", "timeout": "0"}
    if offset:
        params["offset"] = str(offset)

    data = api_get(token, "getUpdates", params)
    if data is None or not data.get("ok"):
        log("getUpdates failed", "ERROR")
        return 1

    updates = data.get("result", [])
    if not updates:
        log("no new updates")
        return 0

    processed = process_updates(token, updates, allowed, configured)

    new_offset = max(u["update_id"] for u in updates) + 1
    write_offset(new_offset)
    log(f"processed {processed} reply(s), {len(updates)} update(s), next offset={new_offset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
