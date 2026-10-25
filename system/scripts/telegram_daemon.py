#!/usr/bin/env python3
"""telegram_daemon.py — single always-on Telegram consumer.

Long-polls getUpdates, enforces the allowlist, and routes each message:
  approve/no chinook [date] -> writes the Chinook queue .approved marker +
                               Vera wake-flag (rules.yaml: chinook_approved)
  approve/no <id>         -> board_gateway.sh   (unchanged board behavior)
  build: <req>            -> headless claude -p on a review branch (BuildManager)
  merge/discard <branch>  -> merge or drop a tg-build/* branch into master
  <free text>              -> Hermes reply, with rolling conversational memory
Replies via the Bot API. Logs to system/logs/telegram_daemon.log.
Single-instance via flock. Supervised by telegram_watchdog.sh.
"""

import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import telegram_lib as tl
from proc_isolation import ProcTimeout, run_isolated

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
OFFSET_FILE = OS_ROOT / "system" / "vera" / "telegram_poll_offset"
LOG_FILE = OS_ROOT / "system" / "logs" / "telegram_daemon.log"
LOCK_FILE = OS_ROOT / "system" / "locks" / "telegram_daemon.lock"
MEMORY_FILE = OS_ROOT / "system" / "state" / "telegram_context.json"
BOARD_GW = OS_ROOT / "system" / "scripts" / "board_gateway.sh"
HERMES = OS_ROOT / "system" / "scripts" / "hermes_lite.py"
CHINOOK_QUEUE_DIR = (OS_ROOT / "workspace" / "research_synthesis" / "marketing"
                     / "social_media" / "queue")
CHINOOK_APPROVAL_FLAG = OS_ROOT / "data" / "vera" / "chinook_approval_flag"
CHINOOK_MONTHLY_BUILD_FLAG = OS_ROOT / "data" / "vera" / "chinook_monthly_build_flag"
MEDIC_REPAIR_BUILD_FLAG = OS_ROOT / "data" / "vera" / "medic_repair_build_flag"
CHINOOK_DEPLOY_SH = OS_ROOT / "workspace" / "scripts" / "chinook_deploy.sh"
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "6642482228")
LONGPOLL = 25
_log_fh = None


def log(msg, level="INFO"):
    line = f"[{datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}] [{level}] [telegram_daemon] {msg}"
    # When started via the watchdog, stdout is already redirected to LOG_FILE;
    # writing through _log_fh as well would double every line. Prefer the file
    # handle when we have it, otherwise print (interactive/debug runs).
    if _log_fh:
        _log_fh.write(line + "\n")
        _log_fh.flush()
    else:
        print(line, flush=True)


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


# tg-build/<YYYYMMDDTHHMMSS> exactly, matching tl.build_branch_name() — refuses
# any other branch so a chat message can never merge/delete an arbitrary ref.
_BUILD_BRANCH_RE = re.compile(r"^tg-build/\d{8}T\d{6}$")


def merge_branch(branch):
    """Merge a tg-build/* branch into the checked-out branch (master) and
    delete it on success. Returns (ok, detail)."""
    if not _BUILD_BRANCH_RE.match(branch):
        return False, f"refusing to merge non-build branch {branch!r}"
    verify = subprocess.run(["git", "-C", str(OS_ROOT), "rev-parse", "--verify", branch],
                            capture_output=True, text=True)
    if verify.returncode != 0:
        return False, f"branch not found: {branch}"
    pre_head = subprocess.run(["git", "-C", str(OS_ROOT), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["git", "-C", str(OS_ROOT), "merge", "--no-edit", branch],
                       capture_output=True, text=True, timeout=60)
    if r.returncode == 0:
        subprocess.run(["git", "-C", str(OS_ROOT), "branch", "-d", branch],
                       capture_output=True, text=True)
        _redeploy_chinook_site_if_touched(pre_head)
        return True, (r.stdout or "merged").strip()
    subprocess.run(["git", "-C", str(OS_ROOT), "merge", "--abort"],
                   capture_output=True, text=True)
    return False, (r.stderr or r.stdout or "merge failed").strip()


def _redeploy_chinook_site_if_touched(pre_head):
    """A merged build (e.g. Session 10's monthly brief) can add content under
    workspace/chinook_site/ that never goes live on its own — merging only
    updates the git tree, not the deployed dist/. Root-cause fix for the same
    "silent gap" failure class Session 4/12 hit: redeploy automatically
    instead of relying on someone remembering a manual step."""
    diff = subprocess.run(["git", "-C", str(OS_ROOT), "diff", "--name-only", pre_head, "HEAD"],
                          capture_output=True, text=True).stdout
    if "workspace/chinook_site/" not in diff:
        return
    try:
        r = subprocess.run(["bash", str(CHINOOK_DEPLOY_SH)], capture_output=True, text=True,
                           timeout=300, env={**os.environ, "OS_ROOT": str(OS_ROOT)})
        log(f"post-merge chinook redeploy rc={r.returncode}: {(r.stdout or r.stderr)[-300:]}")
    except Exception as e:
        log(f"post-merge chinook redeploy failed: {e}", "ERROR")


def chinook_approve(payload):
    """Approve today's (or a given) Chinook Brief queue entry for publishing —
    daily by default, or the weekly longform when payload is "weekly" or
    "weekly:<date>" (Session 9). Writes the same queue/<prefix><date>.approved
    marker chinook_post.sh already checks (prefix="" for daily, "weekly-" for
    weekly), plus a separate Vera wake-flag (rules.yaml: chinook_approved)
    that triggers chinook_publish.sh. Returns (ok, detail)."""
    weekly = bool(payload) and payload.startswith("weekly:")
    date_str = payload.split(":", 1)[1] if weekly else payload
    date_str = date_str or datetime.now(ZoneInfo("America/Edmonton")).strftime("%Y-%m-%d")
    prefix = "weekly-" if weekly else ""
    label = "weekly " if weekly else ""

    queue_file = CHINOOK_QUEUE_DIR / f"{prefix}{date_str}.json"
    if not queue_file.exists():
        return False, f"no queued {label}Chinook post for {date_str}"
    (CHINOOK_QUEUE_DIR / f"{prefix}{date_str}.approved").touch()
    CHINOOK_APPROVAL_FLAG.parent.mkdir(parents=True, exist_ok=True)
    CHINOOK_APPROVAL_FLAG.write_text(f"{prefix}{date_str}")
    return True, f"{label}{date_str}".strip()


def chinook_discard(payload):
    """Reject a queued Chinook Brief post ("no chinook" / "discard chinook"):
    moves its queue files to queue/archive/ so it stops showing as pending.
    Same payload shape as chinook_approve. Refuses already-approved or posted
    entries — those are in chinook_publish.sh's hands. Returns (ok, detail)."""
    import check_chinook_pending_approval as cpa
    weekly = bool(payload) and payload.startswith("weekly:")
    date_str = payload.split(":", 1)[1] if weekly else payload
    date_str = date_str or datetime.now(ZoneInfo("America/Edmonton")).strftime("%Y-%m-%d")
    prefix = "weekly-" if weekly else ""
    label = "weekly " if weekly else ""
    stem = f"{prefix}{date_str}"

    if not (CHINOOK_QUEUE_DIR / f"{stem}.json").exists():
        return False, f"no queued {label}Chinook post for {date_str}"
    if (CHINOOK_QUEUE_DIR / f"{stem}.approved").exists() or \
            (CHINOOK_QUEUE_DIR / f"{stem}.posted").exists():
        return False, f"{label}{date_str} is already approved — too late to discard"
    cpa.archive_entry(stem, "discarded")
    return True, f"{label}{date_str}".strip()


def discard_branch(branch):
    """Delete a tg-build/* branch without merging. Returns (ok, detail)."""
    if not _BUILD_BRANCH_RE.match(branch):
        return False, f"refusing to discard non-build branch {branch!r}"
    r = subprocess.run(["git", "-C", str(OS_ROOT), "branch", "-D", branch],
                       capture_output=True, text=True)
    return (r.returncode == 0, (r.stdout or r.stderr).strip())


def run_hermes(prompt):
    try:
        # run_isolated (not subprocess.run) so a hung hermes_lite.py/hermes
        # chat call can't leave orphaned grandchildren running forever past
        # this timeout — see proc_isolation.py.
        rc, out, err = run_isolated(
            [sys.executable, str(HERMES), "-q", prompt],
            timeout=300, env={**os.environ, "OS_ROOT": str(OS_ROOT)},
        )
        out = out.strip()
        if rc == 0 and out:
            return out
        log(f"hermes failed rc={rc}: {err.strip()[:300]}", "ERROR")
    except ProcTimeout as e:
        log(f"hermes call {e}", "ERROR")
    except Exception as e:
        log(f"hermes call failed: {e}", "ERROR")
    return "Sorry — I couldn't reach my brain just now. Try again shortly."


def _reply(ctx, chat_id, text, offset):
    """Send a reply and immediately persist the offset past this update.

    Offset is normally committed by the caller after handle_message()
    returns, but a kill/crash between a successful send and that commit
    would redeliver the same update_id on restart and send a second reply
    for it. Persisting right after the send closes that window (down to a
    single local disk write) instead of leaving it open for the rest of
    handle_message's work (memory writes, etc).
    """
    ok = send_message(ctx["token"], chat_id, text)
    _write_offset(offset)
    return ok


def handle_message(msg, ctx, offset):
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
        _reply(ctx, chat_id, status, offset)
        return
    if kind == "chinook_approve":
        ok, detail = chinook_approve(payload)
        log(f"chinook approve '{payload}' -> ok={ok} detail={detail}")
        _reply(ctx, chat_id,
               f"✅ Chinook Brief {detail} approved — deploying site and scheduling posts."
               if ok else f"⚠️ {detail}", offset)
        return
    if kind == "chinook_no":
        ok, detail = chinook_discard(payload)
        log(f"chinook discard '{payload}' -> ok={ok} detail={detail}")
        _reply(ctx, chat_id,
               f"🗑️ Chinook Brief {detail} discarded — archived, nothing posted."
               if ok else f"⚠️ {detail}", offset)
        return
    if kind in ("approve", "no"):
        cmd = f"{kind} {payload}"
        ok, detail = run_board_command(cmd)
        log(f"board '{cmd}' -> ok={ok}")
        _reply(ctx, chat_id,
               f"✅ {cmd}" if ok else f"⚠️ '{cmd}' failed: {detail[:200]}", offset)
        return
    if kind == "merge":
        ok, detail = merge_branch(payload)
        log(f"merge '{payload}' -> ok={ok}")
        _reply(ctx, chat_id,
               f"✅ merged {payload}" if ok else f"⚠️ merge failed: {detail[:300]}", offset)
        return
    if kind == "discard":
        ok, detail = discard_branch(payload)
        log(f"discard '{payload}' -> ok={ok}")
        _reply(ctx, chat_id,
               f"🗑️ discarded {payload}" if ok else f"⚠️ discard failed: {detail[:300]}", offset)
        return

    # chat -> Hermes, with memory
    transcript = ctx["memory"].render(chat_id)
    reply = run_hermes(tl.build_hermes_prompt(transcript, text))
    _reply(ctx, chat_id, reply, offset)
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


def seed_offset(token):
    """When no offset is stored, jump past any backlog so stale messages
    (old approve/build commands) are never processed. getUpdates with
    offset=-1 returns only the most recent update; we store last_id+1.
    Returns the resolved offset (0 if there are no pending updates)."""
    data = api_get(token, "getUpdates", {"offset": "-1", "limit": "1", "timeout": "0"})
    if data and data.get("ok") and data.get("result"):
        new_offset = data["result"][-1]["update_id"] + 1
        _write_offset(new_offset)
        return new_offset
    return 0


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
    if not offset:
        offset = seed_offset(token)
        log(f"cold start — seeded offset to {offset} (skipped backlog)")

    while True:
        _maybe_start_flagged_build(ctx)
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
                    handle_message(msg, ctx, offset)
            except Exception as e:
                log(f"handle_message error: {e}", "ERROR")
            _write_offset(offset)


BUILD_TIMEOUT = 1800  # 30 min
# ars-full (Session 10's monthly escalation) runs research -> write -> review
# -> revise -> finalize over a full month of source material; 30 min is not
# enough. Kept as a per-call override rather than raising BUILD_TIMEOUT
# itself, so the interactive Telegram "build:" path stays fast-failing.
MONTHLY_BUILD_TIMEOUT = 5400  # 90 min
WORKTREE_ROOT = OS_ROOT / ".claude" / "worktrees"


# Flag-triggered claude -p builds — a cron/script process drops a plain-text
# work order at one of these paths, and the next ~25s poll iteration picks
# it up and runs it through this SAME BuildManager instance so it shares the
# single worktree/single-flight lock (chinook_monthly.py's Session 10
# constraint: "reuse BuildManager, don't fork it"). Order matters only in
# that at most one starts per poll iteration — BuildManager.start() itself
# refuses a second concurrent build.
_BUILD_FLAGS = [
    (CHINOOK_MONTHLY_BUILD_FLAG, MONTHLY_BUILD_TIMEOUT),
    (MEDIC_REPAIR_BUILD_FLAG, BUILD_TIMEOUT),
]


def _maybe_start_flagged_build(ctx):
    """Picks up any of _BUILD_FLAGS. Left in place untouched if a build is
    already running — plain queue-and-retry, the flag just survives to the
    next poll iteration instead of being dropped."""
    if ctx["builder"].is_running():
        return
    for flag_path, timeout in _BUILD_FLAGS:
        if not flag_path.exists():
            continue
        request = flag_path.read_text()
        flag_path.unlink()
        status = ctx["builder"].start(request, TELEGRAM_CHAT_ID, ctx["token"],
                                      timeout=timeout)
        log(f"flagged build triggered ({flag_path.name}): {status}")
        return


class BuildManager:
    """Runs one headless `claude -p` build at a time on an isolated branch."""

    def __init__(self):
        self._lock = threading.Lock()
        self._running = False

    def is_running(self):
        return self._running

    def start(self, request, chat_id, token, timeout=BUILD_TIMEOUT):
        with self._lock:
            if self._running:
                return "🔨 A build is already running — hang tight, I'll report back."
            self._running = True
        threading.Thread(target=self._run, args=(request, chat_id, token, timeout),
                         daemon=True).start()
        return "🔨 On it — running Claude. I'll report back when it's done."

    def _invoke_claude(self, request, cwd, timeout):
        try:
            # run_isolated so a headless `claude -p` build that hangs mid
            # tool-call doesn't leave an orphaned subprocess running past
            # timeout — see proc_isolation.py.
            rc, out, err = run_isolated(
                ["claude", "-p", request], cwd=cwd, timeout=timeout,
                env={**os.environ, "HOME": "/opt/data/home"},
            )
            return (rc, (out or err).strip())
        except ProcTimeout:
            return (124, f"timed out after {timeout // 60} minutes")

    def _create_worktree(self, branch, wt):
        WORKTREE_ROOT.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "-C", str(OS_ROOT), "worktree", "add",
                        "-b", branch, str(wt), "HEAD"],
                       capture_output=True, text=True, check=True)

    def _commit_worktree(self, wt, request):
        subprocess.run(["git", "-C", str(wt), "add", "-A"],
                       capture_output=True, text=True)
        subprocess.run(["git", "-C", str(wt), "commit", "-m",
                        f"tg-build: {request[:60]}"],
                       capture_output=True, text=True)

    def _remove_worktree(self, wt):
        subprocess.run(["git", "-C", str(OS_ROOT), "worktree", "remove",
                        str(wt), "--force"], capture_output=True, text=True)

    def _run(self, request, chat_id, token, timeout=BUILD_TIMEOUT):
        branch = tl.build_branch_name()
        wt = WORKTREE_ROOT / branch.replace("/", "-")
        try:
            self._create_worktree(branch, wt)
            rc, out = self._invoke_claude(request, str(wt), timeout)
            self._commit_worktree(wt, request)
            tail = out[-500:] if out else "(no output)"
            if rc == 0:
                send_message(token, chat_id,
                             f"✅ Build done on branch `{branch}`.\n\n{tail}\n\n"
                             f"Reply \"merge {branch}\" to merge into master, "
                             f"or \"discard {branch}\" to drop it.")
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
            self._remove_worktree(wt)
            self._running = False


if __name__ == "__main__":
    sys.exit(main())
