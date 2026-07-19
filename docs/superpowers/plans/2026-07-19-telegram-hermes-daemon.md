# Telegram Hermes Daemon — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the conflicting dual Telegram pollers with a single always-on Hermes daemon that answers phone messages, keeps conversational memory, routes `build:` messages to headless Claude, and is supervised by a watchdog.

**Architecture:** One long-running Python process (`telegram_daemon.py`) is the sole `getUpdates` consumer. Pure, testable helpers live in `telegram_lib.py` (classification, allowlist, chat memory). Replies come from Hermes via `hermes_lite.py`; `approve/no` commands still drive `board_gateway.sh`; `build:` spawns `claude -p` in an isolated git worktree on a review branch. A cron `@reboot` + `*/10` watchdog keeps it alive, matching the existing `bridge_watchdog.sh` idiom.

**Tech Stack:** Python 3 (stdlib only: `urllib`, `subprocess`, `threading`, `fcntl`, `json`), Bash (watchdog), cron, git worktrees, Telegram Bot API, Hermes CLI (`hermes_lite.py`), Claude Code CLI (`claude -p`).

## Global Constraints

- Python: **stdlib only** — no new pip dependencies (matches existing scripts).
- Inference is **Hermes only** for chat replies (`hermes_lite.py -q`); Claude runs only via explicit `build:` prefix. Never wire a paid model into the chat path.
- Env/token lookup order (verbatim from existing code): `/opt/data/home/.claude/channels/telegram/.env`, then `/opt/data/.env`, then `$OS_ROOT/.env`.
- Allowlist is **fail-closed**: if no `TELEGRAM_*` allowlist var is configured, process zero messages.
- All logs go to `system/logs/telegram_daemon.log`, structured `[ts] [LEVEL] [telegram_daemon] msg`. No silent failure.
- System timezone: America/Edmonton. Build branch timestamps use UTC to avoid ambiguity.
- Tests: `unittest` style under `system/scripts/tests/`, imported via `sys.path.insert`, run with `/opt/hermes/venv/bin/python -m pytest`.
- Test/run Python interpreter: `/opt/hermes/venv/bin/python` (fallback `python3`).

## File Structure

- **Create** `system/scripts/telegram_lib.py` — pure helpers: `load_env`, `allowed_user_ids`, `classify`, `ChatMemory`, `build_hermes_prompt`, `build_branch_name`.
- **Create** `system/scripts/telegram_daemon.py` — daemon: `api_get`, `send_message`, `run_board_command`, `run_hermes`, `BuildManager`, `handle_message`, `main`.
- **Create** `workspace/scripts/telegram_watchdog.sh` — pgrep-based supervisor.
- **Create** `system/scripts/tests/test_telegram_lib.py` — unit tests for the pure helpers.
- **Create** `system/scripts/tests/test_telegram_daemon.py` — tests for `classify`-driven dispatch + `BuildManager` lock (with the claude call monkeypatched).
- **Modify** root crontab — remove the `telegram_poll.py` line; add two `telegram_watchdog.sh` lines.
- **Modify** `/opt/data/home/.claude/settings.json` — set `telegram@claude-plugins-official` to `false`.
- **Move** `system/scripts/telegram_poll.py` → `archive/telegram_poll.py`.

---

### Task 1: Classification + allowlist helpers (`telegram_lib.py`)

**Files:**
- Create: `system/scripts/telegram_lib.py`
- Test: `system/scripts/tests/test_telegram_lib.py`

**Interfaces:**
- Consumes: nothing (leaf module).
- Produces:
  - `load_env() -> None` — reads the three env files (order in Global Constraints), `os.environ.setdefault` for each `KEY=VALUE`.
  - `allowed_user_ids() -> tuple[set[int], bool]` — `(ids, configured)`; `configured=True` iff any of `TELEGRAM_HOME_CHANNEL`, `TELEGRAM_CHAT_ID`, `TELEGRAM_ALLOWED_USERS` is non-empty.
  - `classify(text: str) -> tuple[str, str]` — returns `(kind, payload)`, `kind` ∈ `{"build","approve","no","chat"}`. Precedence: `build:` prefix first, then `approve|no <id>`, else `chat`.

- [ ] **Step 1: Write the failing test**

```python
"""test_telegram_lib.py — helpers for the Telegram Hermes daemon."""
import os
import sys
import unittest

_SCRIPTS = os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"), "system", "scripts"
)
sys.path.insert(0, _SCRIPTS)

import telegram_lib as tl  # noqa: E402


class TestClassify(unittest.TestCase):
    def test_build_prefix(self):
        self.assertEqual(tl.classify("build: add a dark mode toggle"),
                         ("build", "add a dark mode toggle"))

    def test_build_prefix_case_insensitive(self):
        self.assertEqual(tl.classify("BUILD:  fix bug")[0], "build")
        self.assertEqual(tl.classify("BUILD:  fix bug")[1], "fix bug")

    def test_approve(self):
        self.assertEqual(tl.classify("approve listing-001"),
                         ("approve", "listing-001"))

    def test_no(self):
        self.assertEqual(tl.classify("no listing-001"),
                         ("no", "listing-001"))

    def test_build_beats_approve(self):
        # a build request that happens to mention approve stays a build
        self.assertEqual(tl.classify("build: approve the staging deploy")[0],
                         "build")

    def test_plain_chat(self):
        self.assertEqual(tl.classify("what's the weather tomorrow?"),
                         ("chat", "what's the weather tomorrow?"))


class TestAllowlist(unittest.TestCase):
    def setUp(self):
        for k in ("TELEGRAM_HOME_CHANNEL", "TELEGRAM_CHAT_ID",
                  "TELEGRAM_ALLOWED_USERS"):
            os.environ.pop(k, None)

    def test_unconfigured_is_fail_closed(self):
        ids, configured = tl.allowed_user_ids()
        self.assertFalse(configured)
        self.assertEqual(ids, set())

    def test_configured_parses_ids(self):
        os.environ["TELEGRAM_ALLOWED_USERS"] = "123, 456 -789"
        ids, configured = tl.allowed_user_ids()
        self.assertTrue(configured)
        self.assertEqual(ids, {123, 456, -789})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_lib.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'telegram_lib'`.

- [ ] **Step 3: Write minimal implementation**

Create `system/scripts/telegram_lib.py`:

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_lib.py -v`
Expected: PASS (8 tests).

- [ ] **Step 5: Commit**

```bash
git add system/scripts/telegram_lib.py system/scripts/tests/test_telegram_lib.py
git commit -m "feat(telegram): classification + allowlist helpers"
```

---

### Task 2: Conversational memory (`ChatMemory` in `telegram_lib.py`)

**Files:**
- Modify: `system/scripts/telegram_lib.py`
- Test: `system/scripts/tests/test_telegram_lib.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `class ChatMemory(path: Path, max_turns: int = 10, max_chars: int = 4000)`
    - `append(chat_id: int, role: str, text: str) -> None` — role is `"user"` or `"bot"`; persists to JSON `{ "<chat_id>": [ {"role","text"}, ... ] }`, trimming to the last `max_turns` turns and dropping oldest turns until the rendered transcript is `<= max_chars`.
    - `render(chat_id: int) -> str` — `"You: ...\nBot: ...\n"` transcript; `""` when empty.
  - `build_hermes_prompt(transcript: str, message: str) -> str` — transcript (if any) + the new user message, framed for a reply.

- [ ] **Step 1: Write the failing test**

Append to `system/scripts/tests/test_telegram_lib.py`:

```python
import tempfile
from pathlib import Path


class TestChatMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "ctx.json"

    def test_append_and_render_roundtrip(self):
        mem = tl.ChatMemory(self.tmp)
        mem.append(42, "user", "hi")
        mem.append(42, "bot", "hello there")
        self.assertEqual(mem.render(42), "You: hi\nBot: hello there\n")

    def test_render_empty_is_blank(self):
        self.assertEqual(tl.ChatMemory(self.tmp).render(99), "")

    def test_trims_to_max_turns(self):
        mem = tl.ChatMemory(self.tmp, max_turns=2)
        for i in range(5):
            mem.append(1, "user", f"m{i}")
        rendered = mem.render(1)
        self.assertNotIn("m0", rendered)
        self.assertIn("m4", rendered)
        self.assertEqual(rendered.count("\n"), 2)

    def test_persists_across_instances(self):
        tl.ChatMemory(self.tmp).append(7, "user", "remember me")
        self.assertIn("remember me", tl.ChatMemory(self.tmp).render(7))

    def test_build_hermes_prompt_includes_history(self):
        p = tl.build_hermes_prompt("You: hi\nBot: hey\n", "and now?")
        self.assertIn("You: hi", p)
        self.assertIn("and now?", p)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_lib.py::TestChatMemory -v`
Expected: FAIL — `AttributeError: module 'telegram_lib' has no attribute 'ChatMemory'`.

- [ ] **Step 3: Write minimal implementation**

Append to `system/scripts/telegram_lib.py`:

```python
import json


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
        label = {"user": "You", "bot": "Bot"}
        return "".join(f"{label.get(t['role'], t['role'])}: {t['text']}\n"
                       for t in turns)

    def render(self, chat_id):
        return self._render_turns(self._load().get(str(chat_id), []))


def build_hermes_prompt(transcript, message):
    if transcript:
        return (
            "You are a concise, helpful assistant replying over Telegram. "
            "Here is the recent conversation:\n\n"
            f"{transcript}\nThe user just said: {message}\n\n"
            "Reply to their latest message."
        )
    return (
        "You are a concise, helpful assistant replying over Telegram. "
        f"The user said: {message}\n\nReply to them."
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_lib.py -v`
Expected: PASS (all Task 1 + Task 2 tests).

- [ ] **Step 5: Commit**

```bash
git add system/scripts/telegram_lib.py system/scripts/tests/test_telegram_lib.py
git commit -m "feat(telegram): rolling conversational memory"
```

---

### Task 3: Daemon core — send, dispatch, poll loop (`telegram_daemon.py`)

**Files:**
- Create: `system/scripts/telegram_daemon.py`
- Test: `system/scripts/tests/test_telegram_daemon.py`

**Interfaces:**
- Consumes: `telegram_lib.{load_env, allowed_user_ids, classify, ChatMemory, build_hermes_prompt}`.
- Produces:
  - `api_get(token, method, params=None) -> dict | None`
  - `send_message(token, chat_id, text) -> bool`
  - `run_board_command(cmd: str) -> tuple[bool, str]` — runs `board_gateway.sh --reply "<cmd>"`.
  - `run_hermes(prompt: str) -> str` — runs `hermes_lite.py -q`, returns reply text or a friendly fallback string.
  - `handle_message(msg: dict, ctx: dict) -> None` — the router. `ctx` keys: `token`, `allowed` (set), `memory` (ChatMemory), `builder` (BuildManager, added Task 4).
  - `main() -> int`

**Note for implementer:** `handle_message` is the unit under test. It must call `classify` and, per kind, call the right collaborator. Collaborators (`run_hermes`, `run_board_command`, `send_message`, `builder.start`) are looked up as module attributes so tests can monkeypatch them.

- [ ] **Step 1: Write the failing test**

Create `system/scripts/tests/test_telegram_daemon.py`:

```python
"""test_telegram_daemon.py — dispatch routing for the Telegram Hermes daemon."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = os.path.join(
    os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"), "system", "scripts"
)
sys.path.insert(0, _SCRIPTS)

import telegram_lib as tl  # noqa: E402
import telegram_daemon as td  # noqa: E402


def _msg(text, uid=123, chat=123):
    return {"from": {"id": uid}, "chat": {"id": chat}, "text": text}


class TestDispatch(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.hermes_calls = []
        self.board_calls = []
        self.builds = []
        td.send_message = lambda token, chat_id, text: self.sent.append((chat_id, text)) or True
        td.run_hermes = lambda prompt: self.hermes_calls.append(prompt) or "hermes says hi"
        td.run_board_command = lambda cmd: self.board_calls.append(cmd) or (True, "ok")
        builder = type("B", (), {"start": lambda self, req, chat, token: self.__dict__.setdefault("_c", req) or "on it"})()
        self.ctx = {
            "token": "T",
            "allowed": {123},
            "memory": tl.ChatMemory(Path(tempfile.mkdtemp()) / "c.json"),
            "builder": type("B2", (), {"start": lambda s, req, chat, token: self.builds.append(req) or "on it"})(),
        }

    def test_unknown_sender_ignored(self):
        td.handle_message(_msg("hi", uid=999), self.ctx)
        self.assertEqual(self.sent, [])

    def test_chat_routes_to_hermes(self):
        td.handle_message(_msg("hello"), self.ctx)
        self.assertEqual(len(self.hermes_calls), 1)
        self.assertEqual(self.sent[-1], (123, "hermes says hi"))

    def test_approve_routes_to_board(self):
        td.handle_message(_msg("approve listing-001"), self.ctx)
        self.assertEqual(self.board_calls, ["approve listing-001"])

    def test_build_routes_to_builder(self):
        td.handle_message(_msg("build: add a toggle"), self.ctx)
        self.assertEqual(self.builds, ["add a toggle"])

    def test_chat_is_remembered(self):
        td.handle_message(_msg("hello"), self.ctx)
        self.assertIn("hello", self.ctx["memory"].render(123))
        self.assertIn("hermes says hi", self.ctx["memory"].render(123))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_daemon.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'telegram_daemon'`.

- [ ] **Step 3: Write minimal implementation**

Create `system/scripts/telegram_daemon.py` (BuildManager is stubbed here; fleshed out in Task 4):

```python
#!/usr/bin/env python3
"""telegram_daemon.py — single always-on Telegram consumer.

Long-polls getUpdates, enforces the allowlist, and routes each message:
  approve/no <id> -> board_gateway.sh   (unchanged board behavior)
  build: <req>    -> headless claude -p on a review branch (BuildManager)
  <free text>     -> Hermes reply, with rolling conversational memory
Replies via the Bot API. Logs to system/logs/telegram_daemon.log.
Single-instance via flock. Supervised by telegram_watchdog.sh.
"""

import fcntl
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import telegram_lib as tl

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
OFFSET_FILE = OS_ROOT / "system" / "vera" / "telegram_poll_offset"
LOG_FILE = OS_ROOT / "system" / "logs" / "telegram_daemon.log"
LOCK_FILE = OS_ROOT / "system" / "locks" / "telegram_daemon.lock"
MEMORY_FILE = OS_ROOT / "system" / "state" / "telegram_context.json"
BOARD_GW = OS_ROOT / "system" / "scripts" / "board_gateway.sh"
HERMES = OS_ROOT / "system" / "scripts" / "hermes_lite.py"
LONGPOLL = 25
_log_fh = None


def log(msg, level="INFO"):
    line = f"[{datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}] [{level}] [telegram_daemon] {msg}"
    print(line, flush=True)
    if _log_fh:
        _log_fh.write(line + "\n")
        _log_fh.flush()


def api_get(token, method, params=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        url += "?" + "&".join(f"{k}={v}" for k, v in params.items())
    req = urllib.request.Request(url, headers={"User-Agent": "agentic-os/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=LONGPOLL + 10) as resp:
            return json.loads(resp.read())
    except Exception as e:
        log(f"{method} failed: {e}", "ERROR")
        return None


def send_message(token, chat_id, text):
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    req = urllib.request.Request(url, data=payload,
                                headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read()).get("ok", False)
    except Exception as e:
        log(f"sendMessage failed: {e}", "ERROR")
        return False


def run_board_command(cmd):
    try:
        r = subprocess.run(["bash", str(BOARD_GW), "--reply", cmd],
                           capture_output=True, text=True, timeout=30,
                           env={**os.environ, "OS_ROOT": str(OS_ROOT)})
        return (r.returncode == 0, r.stdout.strip() or r.stderr.strip())
    except Exception as e:
        return (False, str(e))


def run_hermes(prompt):
    try:
        r = subprocess.run([sys.executable, str(HERMES), "-q", prompt],
                           capture_output=True, text=True, timeout=300,
                           env={**os.environ, "OS_ROOT": str(OS_ROOT)})
        out = r.stdout.strip()
        if r.returncode == 0 and out:
            return out
        log(f"hermes failed rc={r.returncode}: {r.stderr.strip()[:300]}", "ERROR")
    except Exception as e:
        log(f"hermes call failed: {e}", "ERROR")
    return "Sorry — I couldn't reach my brain just now. Try again shortly."


def handle_message(msg, ctx):
    sender = msg.get("from", {}).get("id")
    chat_id = msg.get("chat", {}).get("id")
    if sender not in ctx["allowed"]:
        log(f"ignoring message from unknown user {sender}")
        return
    text = (msg.get("text") or "").strip()
    if not text:
        return
    kind, payload = tl.classify(text)

    if kind == "build":
        status = ctx["builder"].start(payload, chat_id, ctx["token"])
        send_message(ctx["token"], chat_id, status)
        return
    if kind in ("approve", "no"):
        cmd = f"{kind} {payload}"
        ok, detail = run_board_command(cmd)
        log(f"board '{cmd}' -> ok={ok}")
        send_message(ctx["token"], chat_id,
                     f"✅ {cmd}" if ok else f"⚠️ '{cmd}' failed: {detail[:200]}")
        return

    # chat -> Hermes, with memory
    transcript = ctx["memory"].render(chat_id)
    reply = run_hermes(tl.build_hermes_prompt(transcript, text))
    send_message(ctx["token"], chat_id, reply)
    ctx["memory"].append(chat_id, "user", text)
    ctx["memory"].append(chat_id, "bot", reply)


def _read_offset():
    if OFFSET_FILE.is_file():
        try:
            return int(OFFSET_FILE.read_text().strip())
        except ValueError:
            pass
    return 0


def _write_offset(offset):
    OFFSET_FILE.parent.mkdir(parents=True, exist_ok=True)
    OFFSET_FILE.write_text(str(offset))


def main():
    global _log_fh
    for d in (LOG_FILE.parent, LOCK_FILE.parent, MEMORY_FILE.parent):
        d.mkdir(parents=True, exist_ok=True)
    _log_fh = open(LOG_FILE, "a")

    lock_fd = open(LOCK_FILE, "w")
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another instance running — exiting", "WARN")
        return 0

    tl.load_env()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        log("TELEGRAM_BOT_TOKEN not set — aborting", "ERROR")
        return 1
    allowed, configured = tl.allowed_user_ids()
    if not configured:
        log("allowlist NOT configured — refusing all messages", "ERROR")
    log(f"daemon up — allowlist {len(allowed)} id(s), long-poll {LONGPOLL}s")

    ctx = {
        "token": token,
        "allowed": allowed,
        "memory": tl.ChatMemory(MEMORY_FILE),
        "builder": BuildManager(),
    }
    offset = _read_offset()

    while True:
        params = {"limit": "20", "timeout": str(LONGPOLL)}
        if offset:
            params["offset"] = str(offset)
        data = api_get(token, "getUpdates", params)
        if not data or not data.get("ok"):
            time.sleep(5)
            continue
        for upd in data.get("result", []):
            offset = upd["update_id"] + 1
            msg = upd.get("message") or upd.get("edited_message")
            if not msg:
                continue
            try:
                if configured:
                    handle_message(msg, ctx)
            except Exception as e:
                log(f"handle_message error: {e}", "ERROR")
            _write_offset(offset)


# Stub replaced with full implementation in Task 4.
class BuildManager:
    def start(self, request, chat_id, token):
        return "Build escalation not yet enabled."


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_daemon.py -v`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add system/scripts/telegram_daemon.py system/scripts/tests/test_telegram_daemon.py
git commit -m "feat(telegram): daemon core — send, dispatch, poll loop"
```

---

### Task 4: Claude `build:` escalation (`BuildManager`)

**Files:**
- Modify: `system/scripts/telegram_daemon.py` (replace the `BuildManager` stub)
- Test: `system/scripts/tests/test_telegram_daemon.py`

**Interfaces:**
- Consumes: `tl.build_branch_name`, `send_message`, `subprocess`, `threading`.
- Produces:
  - `class BuildManager` with:
    - `start(request: str, chat_id: int, token: str) -> str` — if a build is already running, returns the "already running" string and does nothing else; otherwise sets the running flag, spawns a background worker thread, and returns the "on it" string.
    - `_run(request, chat_id, token) -> None` — worker: creates worktree + branch, runs `claude -p`, commits any changes on the branch, sends the follow-up, cleans up, clears the running flag. (Tested via monkeypatching `_invoke_claude`.)
    - `_invoke_claude(request: str, cwd: str) -> tuple[int, str]` — the actual `claude -p` call; a seam for tests.

**Note for implementer:** the worker must clear the running flag in a `finally` so a crash can't wedge the lock. Tests monkeypatch `_invoke_claude` and `send_message` so no real Claude run or Telegram call happens.

- [ ] **Step 1: Write the failing test**

Append to `system/scripts/tests/test_telegram_daemon.py`:

```python
import threading


class TestBuildManager(unittest.TestCase):
    def setUp(self):
        self.sent = []
        td.send_message = lambda token, chat_id, text: self.sent.append(text) or True

    def test_single_build_lock(self):
        bm = td.BuildManager()
        gate = threading.Event()
        bm._invoke_claude = lambda request, cwd: (gate.wait(5), (0, "done"))[1]
        first = bm.start("task one", 1, "T")
        second = bm.start("task two", 1, "T")   # while first still running
        self.assertIn("on it", first.lower())
        self.assertIn("already", second.lower())
        gate.set()
        for _ in range(50):
            if not bm.is_running():
                break
            threading.Event().wait(0.1)
        self.assertFalse(bm.is_running())

    def test_reports_branch_on_success(self):
        bm = td.BuildManager()
        bm._invoke_claude = lambda request, cwd: (0, "made the change")
        bm.start("do a thing", 1, "T")
        for _ in range(50):
            if not bm.is_running():
                break
            threading.Event().wait(0.1)
        joined = "\n".join(self.sent)
        self.assertIn("tg-build/", joined)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_daemon.py::TestBuildManager -v`
Expected: FAIL — stub `BuildManager` has no `_invoke_claude` / `is_running`.

- [ ] **Step 3: Write minimal implementation**

Replace the stub `BuildManager` block in `telegram_daemon.py` with:

```python
import shutil
import threading

BUILD_TIMEOUT = 1800  # 30 min
WORKTREE_ROOT = OS_ROOT / ".claude" / "worktrees"


class BuildManager:
    """Runs one headless `claude -p` build at a time on an isolated branch."""

    def __init__(self):
        self._lock = threading.Lock()
        self._running = False

    def is_running(self):
        return self._running

    def start(self, request, chat_id, token):
        with self._lock:
            if self._running:
                return "🔨 A build is already running — hang tight, I'll report back."
            self._running = True
        threading.Thread(target=self._run, args=(request, chat_id, token),
                         daemon=True).start()
        return "🔨 On it — running Claude. I'll report back when it's done."

    def _invoke_claude(self, request, cwd):
        try:
            r = subprocess.run(["claude", "-p", request], cwd=cwd,
                               capture_output=True, text=True, timeout=BUILD_TIMEOUT,
                               env={**os.environ, "HOME": "/opt/data/home"})
            return (r.returncode, (r.stdout or r.stderr).strip())
        except subprocess.TimeoutExpired:
            return (124, "timed out after 30 minutes")

    def _run(self, request, chat_id, token):
        branch = tl.build_branch_name()
        wt = WORKTREE_ROOT / branch.replace("/", "-")
        try:
            WORKTREE_ROOT.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "-C", str(OS_ROOT), "worktree", "add",
                            "-b", branch, str(wt), "HEAD"],
                           capture_output=True, text=True, check=True)
            rc, out = self._invoke_claude(request, str(wt))
            # capture any uncommitted changes on the branch for review
            subprocess.run(["git", "-C", str(wt), "add", "-A"],
                           capture_output=True, text=True)
            subprocess.run(["git", "-C", str(wt), "commit", "-m",
                            f"tg-build: {request[:60]}"],
                           capture_output=True, text=True)
            tail = out[-500:] if out else "(no output)"
            if rc == 0:
                send_message(token, chat_id,
                             f"✅ Build done on branch `{branch}` — review & merge.\n\n{tail}")
            else:
                send_message(token, chat_id,
                             f"⚠️ Build exited {rc} on branch `{branch}`.\n\n{tail}")
        except subprocess.CalledProcessError as e:
            log(f"build setup failed: {e.stderr}", "ERROR")
            send_message(token, chat_id, f"⚠️ Couldn't start the build: {e.stderr[:200]}")
        except Exception as e:
            log(f"build error: {e}", "ERROR")
            send_message(token, chat_id, f"⚠️ Build error: {str(e)[:200]}")
        finally:
            subprocess.run(["git", "-C", str(OS_ROOT), "worktree", "remove",
                            str(wt), "--force"], capture_output=True, text=True)
            self._running = False
```

Remove the now-obsolete stub `class BuildManager` at the bottom of the file, and move the `import shutil`/`import threading` additions up with the other imports if preferred (keep `shutil` only if used — if not, drop it to avoid an unused import).

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_daemon.py -v`
Expected: PASS (Task 3 + Task 4 tests).

- [ ] **Step 5: Commit**

```bash
git add system/scripts/telegram_daemon.py system/scripts/tests/test_telegram_daemon.py
git commit -m "feat(telegram): claude build: escalation on review branch"
```

---

### Task 5: Watchdog script

**Files:**
- Create: `workspace/scripts/telegram_watchdog.sh`

**Interfaces:**
- Consumes: `system/scripts/telegram_daemon.py`.
- Produces: a script safe to run from cron `@reboot` and `*/10 * * * *`.

- [ ] **Step 1: Write the script**

Create `workspace/scripts/telegram_watchdog.sh`:

```bash
#!/usr/bin/env bash
# telegram_watchdog.sh — ensures telegram_daemon.py is running; starts if not.
# Cron: @reboot (initial start) + */10 * * * * (crash recovery).
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
set -euo pipefail

DAEMON="${OS_ROOT}/system/scripts/telegram_daemon.py"
LOG="${OS_ROOT}/system/logs/telegram_daemon.log"
PY="/opt/hermes/venv/bin/python"
[[ -x "$PY" ]] || PY="/usr/bin/python3"
TAG="[telegram_watchdog]"

if pgrep -f "telegram_daemon.py" > /dev/null 2>&1; then
    echo "$TAG daemon healthy"
    exit 0
fi

echo "$TAG daemon not running — starting"
HOME=/opt/data/home OS_ROOT="$OS_ROOT" nohup "$PY" "$DAEMON" >> "$LOG" 2>&1 &
sleep 2
if pgrep -f "telegram_daemon.py" > /dev/null 2>&1; then
    echo "$TAG daemon started"
    exit 0
fi
echo "$TAG ERROR: daemon failed to start" >&2
exit 1
```

- [ ] **Step 2: Make executable and smoke-test the start path**

```bash
chmod +x workspace/scripts/telegram_watchdog.sh
OS_ROOT=/opt/data/agentic-os-root workspace/scripts/telegram_watchdog.sh
pgrep -af telegram_daemon.py
```
Expected: prints `daemon not running — starting` then `daemon started`; `pgrep` shows one process. Then run it a second time — expected `daemon healthy` (idempotent, no second instance thanks to the flock in the daemon).

- [ ] **Step 3: Verify single-instance guard**

```bash
OS_ROOT=/opt/data/agentic-os-root workspace/scripts/telegram_watchdog.sh
test "$(pgrep -fc telegram_daemon.py)" -eq 1 && echo "OK single instance"
```
Expected: `OK single instance`.

- [ ] **Step 4: Commit**

```bash
git add workspace/scripts/telegram_watchdog.sh
git commit -m "feat(telegram): watchdog supervisor for the daemon"
```

---

### Task 6: Cutover — retire old poller, disable plugin, wire cron

**Files:**
- Move: `system/scripts/telegram_poll.py` → `archive/telegram_poll.py`
- Modify: root crontab (`crontab -l` / `crontab -`)
- Modify: `/opt/data/home/.claude/settings.json`

**Interfaces:**
- Consumes: Tasks 1–5 (daemon + watchdog must exist and pass tests first).
- Produces: a live system with exactly one Telegram consumer.

- [ ] **Step 1: Stop the competing consumers**

```bash
# stop the interactive Telegram MCP plugin poller (bun process)
pkill -f "telegram/0.0.6" || true
# stop the 5-min cron poller from firing again (removed from crontab in Step 3)
```
Expected: no `bun ... telegram/0.0.6` process remains (`pgrep -af telegram/0.0.6` empty).

- [ ] **Step 2: Disable the Telegram plugin so it won't relaunch**

Edit `/opt/data/home/.claude/settings.json`: set
`"telegram@claude-plugins-official": false` in `enabledPlugins`.
Verify:
```bash
python3 -c "import json;print(json.load(open('/opt/data/home/.claude/settings.json'))['enabledPlugins']['telegram@claude-plugins-official'])"
```
Expected: `False`.

- [ ] **Step 3: Rewrite crontab — remove poll line, add watchdog lines**

```bash
crontab -l > /tmp/cron.bak
# remove the telegram_poll.py line; append watchdog lines
crontab -l | grep -v "telegram_poll.py" > /tmp/cron.new
cat >> /tmp/cron.new <<'EOF'
# ── Telegram Hermes daemon: start on boot, watchdog every 10 min ─────────────
@reboot sleep 40 && /opt/data/agentic-os-root/workspace/scripts/telegram_watchdog.sh >> /opt/data/agentic-os-root/system/logs/telegram_daemon.log 2>&1
*/10 * * * * /opt/data/agentic-os-root/workspace/scripts/telegram_watchdog.sh >> /opt/data/agentic-os-root/system/logs/telegram_daemon.log 2>&1
EOF
crontab /tmp/cron.new
crontab -l | grep -E "telegram"
```
Expected: two `telegram_watchdog.sh` lines, **no** `telegram_poll.py` line.

- [ ] **Step 4: Archive the retired poller**

```bash
git mv system/scripts/telegram_poll.py archive/telegram_poll.py
```

- [ ] **Step 5: Start the daemon and run the full suite**

```bash
OS_ROOT=/opt/data/agentic-os-root workspace/scripts/telegram_watchdog.sh
/opt/hermes/venv/bin/python -m pytest system/scripts/tests/test_telegram_lib.py system/scripts/tests/test_telegram_daemon.py -v
```
Expected: daemon healthy/started; all tests PASS.

- [ ] **Step 6: Live end-to-end verification (with the user)**

Ask the user to, from their phone:
1. Send `hello` → expect a Hermes reply within a few seconds.
2. Send a follow-up referencing the prior message → reply shows memory.
3. Send `build: create a file HELLO.md with the text hi` → expect "On it", then a follow-up naming a `tg-build/<ts>` branch; confirm `git branch --list 'tg-build/*'` shows it and it contains the commit.
4. (If a board item is pending) Send `approve <id>` → board gateway processes it.

Confirm `system/logs/telegram_daemon.log` shows structured lines and no errors.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "chore(telegram): cut over to Hermes daemon; retire poll + plugin"
```

---

## Self-Review

**Spec coverage:**
- Dual-consumer fix → Task 6 (retire poll + plugin, single daemon). ✓
- Hermes replies → Task 3 (`run_hermes`). ✓
- Conversational memory → Task 2 + wired in Task 3. ✓
- `build:` escalation on review branch, single-build lock, timeout → Task 4. ✓
- approve/no board parity → Task 3 (`run_board_command`). ✓
- Allowlist fail-closed → Task 1 + enforced in `main` (Task 3). ✓
- Watchdog + cron @reboot/*/10 → Task 5 + Task 6. ✓
- Logging to telegram_daemon.log, flock single-instance → Task 3. ✓
- Offset persistence / no dual-processing → Task 3 (`_read/_write_offset`). ✓

**Placeholder scan:** No TBD/TODO; every code step has full code. The Task 3 `BuildManager` stub is explicitly a stub, replaced wholesale in Task 4. ✓

**Type consistency:** `classify` returns `(kind, payload)` used identically in Task 3 dispatch. `ChatMemory.append/render` signatures match Task 2 → Task 3 usage. `BuildManager.start(request, chat_id, token)` signature matches Task 3 `ctx["builder"].start(...)` call and Task 4 tests. `send_message(token, chat_id, text)` consistent across daemon + tests. ✓
