# Saturday Grocery-List Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every Saturday 10:00 (America/Edmonton), push the current week's full grocery plan to Colton's Telegram, split into ≤4096-char messages, generating the plan first if it isn't there.

**Architecture:** One new script `send_weekly.py` in the existing `grocery_planning` project: resolve the current ISO-week file, generate it via `generate_plan.py` if missing, split the markdown into chunks on `## ` section boundaries, and send each chunk through the existing `send_telegram.sh`. A single Saturday cron line drives it. Pure functions (`split_markdown`, `resolve_week_path`) are unit-tested; subprocess seams (`send_one`, generate) are monkeypatched in tests.

**Tech Stack:** Python 3 (stdlib + `pathlib`/`subprocess`; `yaml` is only used by the existing generator, not by this script), the existing `generate_plan.py`, `system/scripts/send_telegram.sh`, cron.

## Global Constraints

- Interpreter: `/opt/hermes/venv/bin/python` (the venv that has `yaml`, which `generate_plan.py` needs); fallback `/usr/bin/python3`. Tests run with `/opt/hermes/venv/bin/python -m pytest`.
- Telegram per-message hard limit is 4096 chars; use `max_len=3900` to leave room for the injected part header. No chunk may exceed `max_len`.
- Week file path MUST match the generator exactly: `<grocery_planning>/weekly/week_{year}_W{week_num:02d}.md`, week from `date.today().isocalendar()`.
- Delivery reuses `system/scripts/send_telegram.sh "<text>"` (one message per call); do not reimplement the Bot API.
- Logs: `system/logs/grocery_weekly.log`, structured `[ts] [LEVEL] [grocery_weekly] msg`.
- System timezone is America/Edmonton (cron runs in local time).
- No new pip dependencies.

## File Structure

- **Create** `workspace/grocery_planning/scripts/send_weekly.py` — resolve → generate-if-missing → chunk → send; `--dry-run`; `main()`.
- **Create** `workspace/grocery_planning/scripts/tests/test_send_weekly.py` — unit tests for `split_markdown`, `resolve_week_path`, `send_chunks`, `generate_if_missing`.
- **Modify** root crontab — add one Saturday 10:00 line.

---

### Task 1: Pure helpers — `split_markdown` + `resolve_week_path`

**Files:**
- Create: `workspace/grocery_planning/scripts/send_weekly.py`
- Test: `workspace/grocery_planning/scripts/tests/test_send_weekly.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `split_markdown(text: str, max_len: int = 3900) -> list[str]` — split on top-level `## ` sections, greedily pack whole sections per chunk; hard-split any single section that exceeds `max_len` on line boundaries; never emit a chunk longer than `max_len`; concatenating the returned chunks reproduces `text` (no content added or lost). Empty/whitespace-only chunks are dropped.
  - `resolve_week_path(base_dir, today=None) -> tuple[str, pathlib.Path]` — returns `(week_label, path)`; `week_label = f"{year}-W{week_num:02d}"` from `(today or date.today()).isocalendar()`; `path = Path(base_dir)/"weekly"/f"week_{week_label.replace('-', '_')}.md"`.

- [ ] **Step 1: Write the failing test**

Create `workspace/grocery_planning/scripts/tests/test_send_weekly.py`:

```python
"""Tests for grocery_planning send_weekly.py."""
import os
import sys
import unittest
from datetime import date
from pathlib import Path

_SCRIPTS = os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"),
    "workspace", "grocery_planning", "scripts",
)
sys.path.insert(0, _SCRIPTS)

import send_weekly as sw  # noqa: E402


class TestResolveWeekPath(unittest.TestCase):
    def test_known_date(self):
        label, path = sw.resolve_week_path("/base", today=date(2026, 7, 20))
        self.assertEqual(label, "2026-W30")
        self.assertEqual(path, Path("/base/weekly/week_2026_W30.md"))


class TestSplitMarkdown(unittest.TestCase):
    SAMPLE = (
        "# Week 2026-W30 Shopping List\n\n**Budget:** $115\n\n"
        "## Meal Plan\n" + ("meal line\n" * 5) +
        "## Shopping List\n" + ("item line\n" * 5) +
        "## Budget Summary\n" + ("cost line\n" * 3)
    )

    def test_never_exceeds_max_len(self):
        for mx in (40, 100, 3900):
            for c in sw.split_markdown(self.SAMPLE, max_len=mx):
                self.assertLessEqual(len(c), mx)

    def test_concatenation_reproduces_source(self):
        chunks = sw.split_markdown(self.SAMPLE, max_len=100)
        self.assertEqual("".join(chunks), self.SAMPLE)

    def test_packs_small_doc_into_one_chunk(self):
        chunks = sw.split_markdown(self.SAMPLE, max_len=3900)
        self.assertEqual(len(chunks), 1)

    def test_oversized_single_section_is_line_split(self):
        big = "## Big\n" + ("x" * 30 + "\n") * 10  # one section > max_len
        chunks = sw.split_markdown(big, max_len=50)
        self.assertTrue(len(chunks) > 1)
        for c in chunks:
            self.assertLessEqual(len(c), 50)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/grocery_planning/scripts/tests/test_send_weekly.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'send_weekly'`.

- [ ] **Step 3: Write minimal implementation**

Create `workspace/grocery_planning/scripts/send_weekly.py`:

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/grocery_planning/scripts/tests/test_send_weekly.py -v`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add workspace/grocery_planning/scripts/send_weekly.py workspace/grocery_planning/scripts/tests/test_send_weekly.py
git commit -m "feat(grocery): markdown chunker + week-path resolver"
```

---

### Task 2: Delivery — generate-if-missing, send, `main`

**Files:**
- Modify: `workspace/grocery_planning/scripts/send_weekly.py`
- Test: `workspace/grocery_planning/scripts/tests/test_send_weekly.py`

**Interfaces:**
- Consumes: `split_markdown`, `resolve_week_path` (Task 1).
- Produces:
  - `send_one(text: str) -> bool` — send one Telegram message via `send_telegram.sh`; True on success.
  - `send_chunks(chunks: list[str]) -> int` — prefix each with `🛒 Weekly Groceries (i/n)\n\n`, call `send_one`, small sleep between; return the count of failed sends.
  - `generate_if_missing(path: Path) -> bool` — if `path` exists return True; else run `generate_plan.py` and return `path.exists()`.
  - `log(msg, level="INFO") -> None`
  - `main(argv=None) -> int` — resolve → generate-if-missing → (missing → send "not ready" note, return 1) → read → `split_markdown` → `--dry-run` prints chunks else `send_chunks`; return 0 on full success, 1 otherwise.

**Note for implementer:** `send_chunks` and `generate_if_missing` must call `send_one` / `subprocess` as module-level names so tests can monkeypatch `sw.send_one`. The part header is added only at send time — it is NOT part of `split_markdown` output.

- [ ] **Step 1: Write the failing test**

Append to `workspace/grocery_planning/scripts/tests/test_send_weekly.py`:

```python
import tempfile


class TestSendChunks(unittest.TestCase):
    def test_prefixes_and_counts_failures(self):
        sent = []
        # first send fails, rest succeed
        seq = iter([False, True, True])
        sw.send_one = lambda text: sent.append(text) or next(seq)
        sw.SLEEP_BETWEEN = 0
        failures = sw.send_chunks(["a", "b", "c"])
        self.assertEqual(failures, 1)
        self.assertEqual(len(sent), 3)
        self.assertTrue(sent[0].startswith("🛒 Weekly Groceries (1/3)"))
        self.assertTrue(sent[2].startswith("🛒 Weekly Groceries (3/3)"))
        self.assertIn("\n\nc", sent[2])


class TestGenerateIfMissing(unittest.TestCase):
    def test_true_when_present_without_generating(self):
        p = Path(tempfile.mkdtemp()) / "week.md"
        p.write_text("plan")
        # if this tried to generate, it would raise (no generate_plan here) —
        # existence short-circuits before any subprocess call
        self.assertTrue(sw.generate_if_missing(p))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/grocery_planning/scripts/tests/test_send_weekly.py -v`
Expected: FAIL — `AttributeError: module 'send_weekly' has no attribute 'send_chunks'`.

- [ ] **Step 3: Write minimal implementation**

Append to `workspace/grocery_planning/scripts/send_weekly.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/venv/bin/python -m pytest workspace/grocery_planning/scripts/tests/test_send_weekly.py -v`
Expected: PASS (Task 1 + Task 2 tests).

- [ ] **Step 5: Commit**

```bash
git add workspace/grocery_planning/scripts/send_weekly.py workspace/grocery_planning/scripts/tests/test_send_weekly.py
git commit -m "feat(grocery): generate-if-missing, chunked send, dry-run, main"
```

---

### Task 3: Cron wiring + live verification

**Files:**
- Modify: root crontab

**Interfaces:**
- Consumes: `send_weekly.py` (Tasks 1–2).
- Produces: a Saturday 10:00 cron entry.

- [ ] **Step 1: Verify the generator runs clean in this env (dry-run)**

```bash
cd /opt/data/agentic-os-root/workspace/grocery_planning/scripts
/opt/hermes/venv/bin/python generate_plan.py --dry-run 2>&1 | head -20
```
Expected: prints a plan (meal table etc.) with no traceback. If it errors, STOP and report — the generate-if-missing path depends on it.

- [ ] **Step 2: Dry-run the sender on the current week**

```bash
cd /opt/data/agentic-os-root
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python \
  workspace/grocery_planning/scripts/send_weekly.py --dry-run 2>&1 | tail -30
```
Expected: prints N chunk(s), each labeled with its char count and all ≤ 3900; no message is actually sent.

- [ ] **Step 3: One real send (confirms end-to-end + Telegram delivery)**

```bash
cd /opt/data/agentic-os-root
OS_ROOT=/opt/data/agentic-os-root /opt/hermes/venv/bin/python \
  workspace/grocery_planning/scripts/send_weekly.py 2>&1 | tail -5
tail -3 system/logs/grocery_weekly.log
```
Expected: log shows `sent 2026-Wxx: n/n chunk(s) OK`; the plan arrives on the phone as ordered `🛒 Weekly Groceries (i/n)` messages. (Confirm with the user.)

- [ ] **Step 4: Add the Saturday cron line**

```bash
crontab -l > /tmp/cron.bak.grocery
crontab -l | grep -v "send_weekly.py" > /tmp/cron.new
cat >> /tmp/cron.new <<'EOF'
# ── Grocery plan: full weekly list to Telegram every Saturday 10:00 ──────────
0 10 * * 6 /opt/hermes/venv/bin/python /opt/data/agentic-os-root/workspace/grocery_planning/scripts/send_weekly.py >> /opt/data/agentic-os-root/system/logs/grocery_weekly.log 2>&1
EOF
crontab /tmp/cron.new
crontab -l | grep send_weekly
```
Expected: one `send_weekly.py` line at `0 10 * * 6`.

- [ ] **Step 5: Commit**

The crontab is out-of-repo; record the change with an empty commit for provenance.
```bash
git commit --allow-empty -m "chore(grocery): schedule send_weekly.py Saturdays 10:00 (crontab, out-of-repo)"
```

---

## Self-Review

**Spec coverage:**
- Full weekly markdown, chunked ≤4096 → Task 1 `split_markdown` (max_len 3900) + Task 2 `send_chunks`. ✓
- Saturday 10:00 America/Edmonton → Task 3 cron `0 10 * * 6`. ✓
- Generate-if-missing, else "not ready" note → Task 2 `generate_if_missing` + `main`. ✓
- Reuse `send_telegram.sh` → Task 2 `send_one`. ✓
- Week path matches generator exactly → Task 1 `resolve_week_path` (tested against 2026-W30). ✓
- Part headers `🛒 (i/n)` added at send, not in split → Task 2 `send_chunks`; test asserts split concatenation reproduces source. ✓
- Logging to grocery_weekly.log → Task 2 `log`. ✓
- Interpreter with yaml → Global Constraints + Task 3 cron uses `/opt/hermes/venv/bin/python`. ✓
- Error handling (partial send → exit 1; generate fail → note + exit 1) → Task 2 `main`. ✓

**Placeholder scan:** No TBD/TODO; every code step has full code. ✓

**Type consistency:** `split_markdown(text, max_len)->list[str]`, `resolve_week_path(base, today)->(str, Path)`, `send_chunks(list)->int`, `send_one(str)->bool`, `generate_if_missing(Path)->bool`, `main(argv)->int` used consistently across tasks and tests. `SLEEP_BETWEEN` referenced in test is defined in Task 2. ✓
