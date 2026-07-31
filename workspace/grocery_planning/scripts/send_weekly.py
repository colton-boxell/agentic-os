#!/usr/bin/env python3
"""send_weekly.py — deliver next week's grocery plan to Telegram.

Resolves the plan file generate_meal_plan.sh just wrote for next ISO week
(generating it via generate_plan.py if missing), splits the markdown into
Telegram-sized chunks, and sends each via system/scripts/send_telegram.sh.
Intended to run from cron Saturday 10:00, one hour after generate_meal_plan.sh
(Saturday 09:00) — must resolve the SAME week generate_meal_plan.sh targets
(today + 7 days), not the current week, or this sends last week's stale plan.
"""

import os
from datetime import date, timedelta
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
BASE_DIR = Path(__file__).resolve().parent.parent          # grocery_planning/
SCRIPTS_DIR = Path(__file__).resolve().parent              # .../scripts
MAX_LEN = 3900


def resolve_week_path(base_dir, today=None):
    today = today or date.today()
    year, week_num, _ = (today + timedelta(days=7)).isocalendar()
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


import argparse
import subprocess
import sys
import time
from datetime import datetime

SEND_TELEGRAM = OS_ROOT / "system" / "scripts" / "send_telegram.sh"
GENERATOR = SCRIPTS_DIR / "generate_plan.py"
LOG_FILE = OS_ROOT / "system" / "logs" / "grocery_weekly.log"
SLEEP_BETWEEN = 1.0


def log(msg, level="INFO"):
    line = f"[{datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}] [{level}] [grocery_weekly] {msg}"
    print(line, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def send_one(text):
    try:
        r = subprocess.run(["bash", str(SEND_TELEGRAM), text],
                           capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    except Exception as e:
        log(f"send_one failed: {e}", "ERROR")
        return False


def send_chunks(chunks):
    n = len(chunks)
    failures = 0
    for i, chunk in enumerate(chunks, 1):
        msg = f"🛒 Weekly Groceries ({i}/{n})\n\n{chunk}"
        if not send_one(msg):
            failures += 1
            log(f"chunk {i}/{n} failed to send", "ERROR")
        if i < n and SLEEP_BETWEEN:
            time.sleep(SLEEP_BETWEEN)
    return failures


def generate_if_missing(path):
    if path.exists():
        return True
    log(f"{path.name} missing — running generate_plan.py")
    try:
        r = subprocess.run([sys.executable, str(GENERATOR)],
                           cwd=str(SCRIPTS_DIR), capture_output=True, text=True,
                           timeout=300)
        if r.returncode != 0:
            log(f"generate_plan.py failed rc={r.returncode}: {r.stderr.strip()[:300]}", "ERROR")
    except Exception as e:
        log(f"generate_plan.py error: {e}", "ERROR")
    return path.exists()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Send the weekly grocery plan to Telegram")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print chunks instead of sending")
    args = parser.parse_args(argv)

    week_label, path = resolve_week_path(BASE_DIR)
    if not generate_if_missing(path):
        log(f"no plan for {week_label} and could not generate one", "ERROR")
        if not args.dry_run:
            send_one(f"⚠️ This week's grocery plan ({week_label}) isn't ready yet.")
        return 1

    text = path.read_text()
    chunks = split_markdown(text)
    if args.dry_run:
        for i, c in enumerate(chunks, 1):
            print(f"----- chunk {i}/{len(chunks)} ({len(c)} chars) -----")
            print(c)
        log(f"dry-run: {week_label} -> {len(chunks)} chunk(s)")
        return 0

    failures = send_chunks(chunks)
    log(f"sent {week_label}: {len(chunks)-failures}/{len(chunks)} chunk(s) OK")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
