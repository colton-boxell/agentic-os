#!/usr/bin/env python3
"""telegram_lib.py — pure helpers for telegram_daemon.py (no I/O side effects
beyond env + the chat-memory file). Kept dependency-free for easy testing."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
CHAT_ID_KEYS = ("TELEGRAM_HOME_CHANNEL", "TELEGRAM_CHAT_ID", "TELEGRAM_ALLOWED_USERS")

_BUILD_RE = re.compile(r"^\s*build:\s*(.+)$", re.IGNORECASE | re.DOTALL)
# merge/discard target only tg-build/* branches (the daemon's own build output) —
# checked before _REPLY_RE so "merge" is never swallowed as an unmatched "chat".
_MERGE_RE = re.compile(r"^\s*(merge|discard)\s+(tg-build/\S+)\s*$", re.IGNORECASE)
# Checked before _REPLY_RE, same precedence reason as _MERGE_RE: otherwise
# "approve chinook" is swallowed as board-approve with payload "chinook".
# "weekly" and date groups are both optional — the daemon defaults to today's
# daily post when absent (Session 9: "approve chinook weekly [date]" targets
# the weekly longform's own queue/approved files instead).
_CHINOOK_RE = re.compile(
    r"^\s*(approve|no|discard)\s+chinook(?:\s+(weekly))?(?:\s+(\d{4}-\d{2}-\d{2}))?\s*$",
    re.IGNORECASE,
)
# Anchored at both ends, same convention as _MERGE_RE/_CHINOOK_RE above.
# Previously used .search() (matched anywhere in the message), so ordinary
# chat like "no worries" or "I think we should approve req-123" silently
# fired a real board deny/approve as a side effect — fixed 2026-09-07 as
# part of the telegram_daemon -> native-gateway migration.
_REPLY_RE = re.compile(r"^\s*(approve|no)\s+([\w-]+)\s*$", re.IGNORECASE)


def load_env():
    for path in (
        Path("/opt/data/home/.claude/channels/telegram/.env"),
        Path("/opt/data/.env"),
        OS_ROOT / ".env",
    ):
        if not path.is_file():
            continue
        # This runs as different users depending on caller (telegram_daemon.py
        # as root historically; the telegram-ops gateway plugin as the hermes
        # user) — a later candidate being unreadable to the current user
        # (e.g. /opt/data/.env is 640 root:root) must not abort the whole
        # cascade when an earlier candidate already supplied what's needed.
        try:
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, _, v = line.partition("=")
                        os.environ.setdefault(k.strip(), v.strip())
        except OSError:
            continue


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
    """Return (kind, payload). kind in {build, approve, no, merge, discard,
    chinook_approve, chinook_no, chat}. "no chinook" and "discard chinook"
    both classify as chinook_no (archive the queued post). For chinook_*, payload is a
    YYYY-MM-DD date string, "weekly" + optional ":YYYY-MM-DD", or None
    (caller defaults to today's daily post)."""
    m = _BUILD_RE.match(text)
    if m:
        return ("build", m.group(1).strip())
    m = _MERGE_RE.match(text)
    if m:
        return (m.group(1).lower(), m.group(2))
    m = _CHINOOK_RE.match(text)
    if m:
        kind = "chinook_approve" if m.group(1).lower() == "approve" else "chinook_no"
        weekly, date_str = m.group(2), m.group(3)
        payload = f"weekly:{date_str or ''}" if weekly else date_str
        return (kind, payload)
    m = _REPLY_RE.match(text)
    if m:
        return (m.group(1).lower(), m.group(2))
    return ("chat", text.strip())


def build_branch_name():
    return "tg-build/" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


class ChatMemory:
    """Rolling per-chat window persisted as JSON: {chat_id: [{role,text}]}."""

    def __init__(self, path, max_turns=10, max_chars=4000):
        self.path = Path(path)
        self.max_turns = max_turns
        self.max_chars = max_chars

    def _load(self):
        if self.path.is_file():
            try:
                return json.loads(self.path.read_text())
            except (ValueError, OSError):
                return {}
        return {}

    def append(self, chat_id, role, text):
        data = self._load()
        key = str(chat_id)
        turns = data.get(key, [])
        turns.append({"role": role, "text": text})
        turns = turns[-self.max_turns:]
        # drop oldest until rendered size fits the char budget
        while turns and len(self._render_turns(turns)) > self.max_chars:
            turns = turns[1:]
        data[key] = turns
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data))

    @staticmethod
    def _render_turns(turns):
        label = {"user": "User", "bot": "Assistant"}
        return "".join(f"{label.get(t['role'], t['role'])}: {t['text']}\n"
                       for t in turns)

    def render(self, chat_id):
        return self._render_turns(self._load().get(str(chat_id), []))


def build_hermes_prompt(transcript, message):
    if transcript:
        return (
            "You are a concise, helpful assistant replying over Telegram. "
            "Here is the recent conversation — lines marked 'User:' were sent "
            "by the person you are talking to, and lines marked 'Assistant:' "
            "were sent by you:\n\n"
            f"{transcript}\nThe user has now sent: {message}\n\n"
            "Reply to their latest message."
        )
    return (
        "You are a concise, helpful assistant replying over Telegram. "
        f"The user said: {message}\n\nReply to them."
    )
