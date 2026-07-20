#!/usr/bin/env python3
"""send_weekly.py — deliver the current week's grocery plan to Telegram.

Resolves this ISO week's plan file (generating it via generate_plan.py if
missing), splits the markdown into Telegram-sized chunks, and sends each via
system/scripts/send_telegram.sh. Intended to run from cron Saturday 10:00.
"""

import os
from datetime import date
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
BASE_DIR = Path(__file__).resolve().parent.parent          # grocery_planning/
SCRIPTS_DIR = Path(__file__).resolve().parent              # .../scripts
MAX_LEN = 3900


def resolve_week_path(base_dir, today=None):
    today = today or date.today()
    year, week_num, _ = today.isocalendar()
    week_label = f"{year}-W{week_num:02d}"
    path = Path(base_dir) / "weekly" / f"week_{week_label.replace('-', '_')}.md"
    return week_label, path


def _sections(text):
    """Split text into blocks: preamble + each top-level '## ' section."""
    sections, cur = [], []
    for line in text.splitlines(keepends=True):
        if line.startswith("## ") and cur:
            sections.append("".join(cur))
            cur = [line]
        else:
            cur.append(line)
    if cur:
        sections.append("".join(cur))
    return sections


def split_markdown(text, max_len=MAX_LEN):
    chunks, buf = [], ""
    for sec in _sections(text):
        if len(sec) > max_len:
            if buf:
                chunks.append(buf)
                buf = ""
            part = ""
            for line in sec.splitlines(keepends=True):
                while len(line) > max_len:          # a single monster line
                    if part:
                        chunks.append(part)
                        part = ""
                    chunks.append(line[:max_len])
                    line = line[max_len:]
                if len(part) + len(line) > max_len:
                    chunks.append(part)
                    part = ""
                part += line
            if part:
                chunks.append(part)
        elif len(buf) + len(sec) > max_len:
            chunks.append(buf)
            buf = sec
        else:
            buf += sec
    if buf:
        chunks.append(buf)
    return [c for c in chunks if c.strip()]
