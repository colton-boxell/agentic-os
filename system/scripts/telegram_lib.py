#!/usr/bin/env python3
"""telegram_lib.py — pure helpers for telegram_daemon.py (no I/O side effects
beyond env + the chat-memory file). Kept dependency-free for easy testing."""

import os
import re
from datetime import datetime, timezone
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
CHAT_ID_KEYS = ("TELEGRAM_HOME_CHANNEL", "TELEGRAM_CHAT_ID", "TELEGRAM_ALLOWED_USERS")

_BUILD_RE = re.compile(r"^\s*build:\s*(.+)$", re.IGNORECASE | re.DOTALL)
_REPLY_RE = re.compile(r"\b(approve|no)\s+([\w-]+)\b", re.IGNORECASE)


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


def allowed_user_ids():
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


def classify(text):
    """Return (kind, payload). kind in {build, approve, no, chat}."""
    m = _BUILD_RE.match(text)
    if m:
        return ("build", m.group(1).strip())
    m = _REPLY_RE.search(text)
    if m:
        return (m.group(1).lower(), m.group(2))
    return ("chat", text.strip())


def build_branch_name():
    return "tg-build/" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
