#!/usr/bin/env python3
"""
Watches raw/inbox/ for new PDF and CSV statement files, routes them to the
correct subfolder, then triggers the full pipeline automatically.

Usage:
    ./venv/bin/python scripts/watch.py          # runs until Ctrl-C
    ./venv/bin/python scripts/watch.py --once   # process inbox once and exit

Routing rules (by file content / name):
  PDF  TD_ / aeroplan / visa in name   → raw/credit_card/
  PDF  statement*.pdf (PC Mastercard)  → raw/credit_card/
  PDF  mortgage / consolidation        → raw/  (parsed as loan/mortgage)
  CSV  contains "INTEREST CHARGE" or   → raw/credit_card/
       "PAYMENT - THANK YOU"
  CSV  contains chequing account hints → raw/chequing/
  CSV  contains savings account hints  → raw/savings/
  CSV  undetected                      → raw/credit_card/  (safest default)
"""
import re
import sys
import shutil
import logging
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INBOX    = BASE_DIR / "raw" / "inbox"
LOG_FILE = BASE_DIR / "logs" / "watch.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)-7s  %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

# Seconds to wait after a file appears before touching it (let upload finish)
SETTLE_SECONDS = 5


def _detect_csv_type(path: Path) -> str:
    """Peek at a CSV to determine account type. Returns 'credit_card', 'chequing', or 'savings'."""
    try:
        text = path.read_text(errors='replace').upper()
    except Exception:
        return 'credit_card'

    cc_signals    = ['INTEREST CHARGE', 'PAYMENT - THANK YOU', 'PURCHASE INTEREST']
    chq_signals   = ['DIRECT DEPOSIT', 'PAYROLL', 'TFR-TO', 'TFR-FR', 'E-TFR']
    sav_signals   = ['INTEREST CREDIT', 'SAVINGS']

    cc_score  = sum(1 for s in cc_signals  if s in text)
    chq_score = sum(1 for s in chq_signals if s in text)
    sav_score = sum(1 for s in sav_signals if s in text)

    if cc_score >= chq_score and cc_score >= sav_score:
        return 'credit_card'
    if sav_score > chq_score:
        return 'savings'
    return 'chequing'


def _destination(path: Path) -> Path:
    """Return the destination path inside raw/ for an inbox file."""
    name  = path.name.lower()
    stem  = path.stem.lower()
    raw   = BASE_DIR / "raw"

    if path.suffix.lower() == '.pdf':
        # Mortgage / consolidation loan PDFs stay at raw/ root
        if any(k in name for k in ('mortgage', 'consolidation', 'loan')):
            return raw / path.name
        # All credit card PDFs → raw/credit_card/
        return raw / 'credit_card' / path.name

    if path.suffix.lower() == '.csv':
        account_type = _detect_csv_type(path)
        return raw / account_type / path.name

    # Unknown extension — leave at raw/ root
    return raw / path.name


def route_file(path: Path) -> Path:
    """Move `path` from inbox to the correct destination. Returns the new path."""
    dest = _destination(path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    # If a file with the same name already exists, append a counter
    if dest.exists():
        counter = 1
        while dest.exists():
            dest = dest.parent / f"{dest.stem}_{counter}{dest.suffix}"
            counter += 1

    shutil.move(str(path), str(dest))
    log.info(f"Routed  {path.name}  →  {dest.relative_to(BASE_DIR)}")
    return dest


def run_pipeline() -> bool:
    """Run ingest → pipeline → report → decide → forecast. Returns True on success."""
    log.info("Starting pipeline run...")
    stages = [
        ('ingest',    ['scripts/ingest.py']),
        ('pipeline',  ['scripts/pipeline.py']),
        ('report',    ['scripts/report.py']),
        ('decide',    ['scripts/decide.py']),
        ('forecast',  ['scripts/forecast.py']),
    ]
    python = str(BASE_DIR / 'venv' / 'bin' / 'python')
    for stage, args in stages:
        cmd = [python] + [str(BASE_DIR / a) for a in args]
        result = subprocess.run(cmd, cwd=BASE_DIR, capture_output=True, text=True)
        if result.returncode != 0:
            log.error(f"Stage '{stage}' failed (exit {result.returncode}):")
            for line in result.stderr.splitlines()[-20:]:
                log.error(f"  {line}")
            return False
        log.info(f"  ✓ {stage}")
    log.info("Pipeline complete.")
    return True


def process_inbox() -> int:
    """Route all files currently in inbox and run pipeline if any were found. Returns file count."""
    files = [f for f in INBOX.iterdir() if f.is_file() and not f.name.startswith('.')]
    if not files:
        return 0

    log.info(f"Found {len(files)} file(s) in inbox: {[f.name for f in files]}")
    time.sleep(SETTLE_SECONDS)  # wait for any in-progress upload to finish

    for f in files:
        try:
            route_file(f)
        except Exception as e:
            log.error(f"Failed to route {f.name}: {e}")

    run_pipeline()
    return len(files)


def watch_loop():
    """Poll inbox every 10 seconds until interrupted."""
    log.info(f"Watching {INBOX} for new statements. Press Ctrl-C to stop.")
    INBOX.mkdir(parents=True, exist_ok=True)
    try:
        while True:
            process_inbox()
            time.sleep(10)
    except KeyboardInterrupt:
        log.info("Watcher stopped.")


if __name__ == '__main__':
    INBOX.mkdir(parents=True, exist_ok=True)
    if '--once' in sys.argv:
        count = process_inbox()
        sys.exit(0 if count >= 0 else 1)
    else:
        watch_loop()
