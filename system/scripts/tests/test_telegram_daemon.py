"""test_telegram_daemon.py — dispatch routing for the Telegram Hermes daemon."""
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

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
        self._write_offset_orig = td._write_offset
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

    def tearDown(self):
        td._write_offset = self._write_offset_orig

    def test_unknown_sender_ignored(self):
        td.handle_message(_msg("hi", uid=999), self.ctx, 1)
        self.assertEqual(self.sent, [])

    def test_chat_routes_to_hermes(self):
        td.handle_message(_msg("hello"), self.ctx, 1)
        self.assertEqual(len(self.hermes_calls), 1)
        self.assertEqual(self.sent[-1], (123, "hermes says hi"))

    def test_approve_routes_to_board(self):
        td.handle_message(_msg("approve listing-001"), self.ctx, 1)
        self.assertEqual(self.board_calls, ["approve listing-001"])

    def test_build_routes_to_builder(self):
        td.handle_message(_msg("build: add a toggle"), self.ctx, 1)
        self.assertEqual(self.builds, ["add a toggle"])

    def test_merge_routes_to_merge_branch(self):
        calls = []
        with unittest.mock.patch.object(td, "merge_branch",
                                        lambda branch: calls.append(branch) or (True, "ok")):
            td.handle_message(_msg("merge tg-build/20260807T213000"), self.ctx, 1)
        self.assertEqual(calls, ["tg-build/20260807T213000"])
        self.assertIn("merged", self.sent[-1][1])

    def test_chinook_approve_routes_to_chinook_approve(self):
        calls = []
        with unittest.mock.patch.object(td, "chinook_approve",
                                        lambda date: calls.append(date) or (True, "2026-08-25")):
            td.handle_message(_msg("approve chinook 2026-08-25"), self.ctx, 1)
        self.assertEqual(calls, ["2026-08-25"])
        self.assertIn("approved", self.sent[-1][1])
        # must not also fall through to the generic board approve path
        self.assertEqual(self.board_calls, [])

    def test_chinook_approve_failure_reply(self):
        with unittest.mock.patch.object(td, "chinook_approve",
                                        lambda date: (False, "no queued Chinook post for 2026-08-25")):
            td.handle_message(_msg("approve chinook 2026-08-25"), self.ctx, 1)
        self.assertIn("no queued", self.sent[-1][1])

    def test_chinook_no_and_discard_route_to_chinook_discard(self):
        for text, expected in (("no chinook", None),
                               ("discard chinook 2026-09-22", "2026-09-22"),
                               ("discard chinook weekly 2026-09-27", "weekly:2026-09-27")):
            calls = []
            with unittest.mock.patch.object(td, "chinook_discard",
                                            lambda p: calls.append(p) or (True, "x")):
                td.handle_message(_msg(text), self.ctx, 1)
            self.assertEqual(calls, [expected], text)
            self.assertIn("discarded", self.sent[-1][1])
        # must not fall through to the board or the merge/discard-branch paths
        self.assertEqual(self.board_calls, [])

    def test_chinook_discard_failure_reply(self):
        with unittest.mock.patch.object(td, "chinook_discard",
                                        lambda p: (False, "no queued Chinook post for 2026-09-28")):
            td.handle_message(_msg("no chinook"), self.ctx, 1)
        self.assertIn("no queued", self.sent[-1][1])


    def test_discard_routes_to_discard_branch(self):
        calls = []
        with unittest.mock.patch.object(td, "discard_branch",
                                        lambda branch: calls.append(branch) or (True, "ok")):
            td.handle_message(_msg("discard tg-build/20260807T213000"), self.ctx, 1)
        self.assertEqual(calls, ["tg-build/20260807T213000"])
        self.assertIn("discarded", self.sent[-1][1])

    def test_chat_is_remembered(self):
        td.handle_message(_msg("hello"), self.ctx, 1)
        self.assertIn("hello", self.ctx["memory"].render(123))
        self.assertIn("hermes says hi", self.ctx["memory"].render(123))

    def test_offset_persisted_immediately_after_send_not_after_full_handling(self):
        """Idempotency: if the process dies right after send_message succeeds
        but before handle_message finishes (e.g. during the memory writes),
        the offset must already be on disk — otherwise a restart redelivers
        the update and sends a duplicate reply."""
        offsets_written = []
        td._write_offset = lambda o: offsets_written.append(o)

        # Simulate a crash the instant memory.append is invoked, i.e. AFTER
        # send_message but before handle_message would normally return.
        def boom(*a, **kw):
            raise RuntimeError("simulated crash after send")
        self.ctx["memory"].append = boom

        with self.assertRaises(RuntimeError):
            td.handle_message(_msg("hello"), self.ctx, 42)

        self.assertEqual(self.sent[-1], (123, "hermes says hi"))
        self.assertIn(42, offsets_written,
                       "offset must be committed before the post-send work runs")

    def test_offset_not_advanced_for_ignored_sender(self):
        offsets_written = []
        td._write_offset = lambda o: offsets_written.append(o)
        td.handle_message(_msg("hi", uid=999), self.ctx, 7)
        self.assertEqual(offsets_written, [])


class TestChinookArchive(unittest.TestCase):
    def setUp(self):
        import check_chinook_pending_approval as cpa
        self.cpa = cpa
        self.q = Path(tempfile.mkdtemp())
        p1 = unittest.mock.patch.object(td, "CHINOOK_QUEUE_DIR", self.q)
        p2 = unittest.mock.patch.object(cpa, "QUEUE_DIR", self.q)
        p3 = unittest.mock.patch.object(cpa, "ARCHIVE_DIR", self.q / "archive")
        for p in (p1, p2, p3):
            p.start()
            self.addCleanup(p.stop)

    def _queue(self, stem, age_days=0, *siblings):
        f = self.q / f"{stem}.json"
        f.write_text("{}")
        t = datetime.now().timestamp() - age_days * 86400
        os.utime(f, (t, t))
        for s in siblings:
            (self.q / f"{stem}.{s}").touch()

    def test_discard_archives_and_marks(self):
        self._queue("2026-09-22")
        self.assertEqual(td.chinook_discard("2026-09-22"), (True, "2026-09-22"))
        self.assertFalse((self.q / "2026-09-22.json").exists())
        self.assertTrue((self.q / "archive" / "2026-09-22.json").exists())
        self.assertTrue((self.q / "archive" / "2026-09-22.discarded").exists())

    def test_discard_weekly_prefix(self):
        self._queue("weekly-2026-09-27")
        ok, detail = td.chinook_discard("weekly:2026-09-27")
        self.assertTrue(ok)
        self.assertTrue((self.q / "archive" / "weekly-2026-09-27.json").exists())

    def test_discard_refuses_approved_and_missing(self):
        self._queue("2026-09-20", 0, "approved")
        ok, detail = td.chinook_discard("2026-09-20")
        self.assertFalse(ok)
        self.assertIn("already approved", detail)
        self.assertTrue((self.q / "2026-09-20.json").exists())
        self.assertFalse(td.chinook_discard("2026-01-01")[0])

    def test_archive_expired_only_old_unapproved(self):
        self._queue("old-unapproved", 8)
        self._queue("recent-unapproved", 3)
        self._queue("old-approved", 30, "approved")
        self._queue("old-posted", 30, "approved", "posted")
        self.assertEqual(self.cpa.archive_expired(), ["old-unapproved"])
        self.assertTrue((self.q / "archive" / "old-unapproved.expired").exists())
        for kept in ("recent-unapproved", "old-approved", "old-posted"):
            self.assertTrue((self.q / f"{kept}.json").exists(), kept)



class TestSeedOffset(unittest.TestCase):
    def setUp(self):
        self._api_get = td.api_get
        self._write_offset = td._write_offset

    def tearDown(self):
        td.api_get = self._api_get
        td._write_offset = self._write_offset

    def test_seed_skips_backlog_to_latest(self):
        td.api_get = lambda token, method, params: {"ok": True, "result": [{"update_id": 500}]}
        writes = []
        td._write_offset = lambda o: writes.append(o)
        self.assertEqual(td.seed_offset("T"), 501)
        self.assertEqual(writes, [501])

    def test_seed_no_updates_returns_zero(self):
        td.api_get = lambda token, method, params: {"ok": True, "result": []}
        td._write_offset = lambda o: (_ for _ in ()).throw(AssertionError("should not write"))
        self.assertEqual(td.seed_offset("T"), 0)


import threading


class TestBuildManager(unittest.TestCase):
    def setUp(self):
        self.sent = []
        td.send_message = lambda token, chat_id, text: self.sent.append(text) or True

    def _stub_git(self, bm):
        bm._create_worktree = lambda branch, wt: None
        bm._commit_worktree = lambda wt, request: None
        bm._remove_worktree = lambda wt: None

    def test_single_build_lock(self):
        bm = td.BuildManager()
        self._stub_git(bm)
        gate = threading.Event()
        bm._invoke_claude = lambda request, cwd, timeout: (gate.wait(5), (0, "done"))[1]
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
        self._stub_git(bm)
        bm._invoke_claude = lambda request, cwd, timeout: (0, "made the change")
        bm.start("do a thing", 1, "T")
        for _ in range(50):
            if not bm.is_running():
                break
            threading.Event().wait(0.1)
        joined = "\n".join(self.sent)
        self.assertIn("tg-build/", joined)


class TestFlaggedBuildDispatch(unittest.TestCase):
    """_maybe_start_flagged_build — the shared poll-loop hook that both
    chinook_monthly.py and system_medic.py's runtime sweep drop a
    claude -p work order through (same BuildManager instance, same
    single-flight lock)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.monthly_flag = Path(self.tmp.name) / "chinook_monthly_build_flag"
        self.medic_flag = Path(self.tmp.name) / "medic_repair_build_flag"
        self._orig_flags = td._BUILD_FLAGS
        td._BUILD_FLAGS = [(self.monthly_flag, 999), (self.medic_flag, 111)]
        self.starts = []

        class FakeBuilder:
            def __init__(self):
                self.running = False

            def is_running(inner_self):
                return inner_self.running

            def start(inner_self, request, chat, token, timeout=None):
                self.starts.append((request, timeout))
                return "on it"

        self.ctx = {"token": "T", "builder": FakeBuilder()}

    def tearDown(self):
        td._BUILD_FLAGS = self._orig_flags
        self.tmp.cleanup()

    def test_no_flags_present_starts_nothing(self):
        td._maybe_start_flagged_build(self.ctx)
        self.assertEqual(self.starts, [])

    def test_medic_flag_alone_starts_a_build_and_is_consumed(self):
        self.medic_flag.write_text("medic repair: fix engineering.chinook_editor")
        td._maybe_start_flagged_build(self.ctx)
        self.assertEqual(len(self.starts), 1)
        self.assertIn("medic repair", self.starts[0][0])
        self.assertEqual(self.starts[0][1], 111)
        self.assertFalse(self.medic_flag.exists())

    def test_monthly_flag_takes_priority_and_medic_flag_is_left_for_next_poll(self):
        self.monthly_flag.write_text("/ars-full monthly brief")
        self.medic_flag.write_text("medic repair: fix x")
        td._maybe_start_flagged_build(self.ctx)
        self.assertEqual(len(self.starts), 1)
        self.assertIn("ars-full", self.starts[0][0])
        self.assertFalse(self.monthly_flag.exists())
        self.assertTrue(self.medic_flag.exists())  # untouched, picked up next iteration

    def test_a_running_build_skips_dispatch_entirely(self):
        self.medic_flag.write_text("medic repair: fix x")
        self.ctx["builder"].running = True
        td._maybe_start_flagged_build(self.ctx)
        self.assertEqual(self.starts, [])
        self.assertTrue(self.medic_flag.exists())  # left in place for the next poll


class TestMergeDiscardBranch(unittest.TestCase):
    def setUp(self):
        self._os_root = td.OS_ROOT
        root = Path(tempfile.mkdtemp())
        td.OS_ROOT = root
        subprocess.run(["git", "init", "-q", "-b", "master", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "t@t.com"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "t"], check=True)
        (root / "f.txt").write_text("base\n")
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "base"], check=True)

    def tearDown(self):
        td.OS_ROOT = self._os_root

    def _make_branch(self, name, content):
        subprocess.run(["git", "-C", str(td.OS_ROOT), "checkout", "-q", "-b", name], check=True)
        (td.OS_ROOT / "f.txt").write_text(content)
        subprocess.run(["git", "-C", str(td.OS_ROOT), "commit", "-q", "-am", "change"], check=True)
        subprocess.run(["git", "-C", str(td.OS_ROOT), "checkout", "-q", "master"], check=True)

    def test_rejects_non_build_branch_name(self):
        ok, detail = td.merge_branch("main")
        self.assertFalse(ok)
        self.assertIn("refusing", detail)

    def test_merge_missing_branch_fails(self):
        ok, detail = td.merge_branch("tg-build/20260807T213000")
        self.assertFalse(ok)
        self.assertIn("not found", detail)

    def test_merge_applies_and_deletes_branch(self):
        self._make_branch("tg-build/20260807T213000", "changed\n")
        ok, _ = td.merge_branch("tg-build/20260807T213000")
        self.assertTrue(ok)
        self.assertEqual((td.OS_ROOT / "f.txt").read_text(), "changed\n")
        branches = subprocess.run(["git", "-C", str(td.OS_ROOT), "branch"],
                                  capture_output=True, text=True).stdout
        self.assertNotIn("tg-build/20260807T213000", branches)

    def test_discard_rejects_non_build_branch_name(self):
        ok, detail = td.discard_branch("main")
        self.assertFalse(ok)
        self.assertIn("refusing", detail)

    def test_discard_deletes_without_merging(self):
        self._make_branch("tg-build/20260807T213000", "changed\n")
        ok, _ = td.discard_branch("tg-build/20260807T213000")
        self.assertTrue(ok)
        self.assertEqual((td.OS_ROOT / "f.txt").read_text(), "base\n")


class TestChinookApprove(unittest.TestCase):
    def setUp(self):
        self._queue_dir = td.CHINOOK_QUEUE_DIR
        self._flag = td.CHINOOK_APPROVAL_FLAG
        root = Path(tempfile.mkdtemp())
        td.CHINOOK_QUEUE_DIR = root / "queue"
        td.CHINOOK_QUEUE_DIR.mkdir(parents=True)
        td.CHINOOK_APPROVAL_FLAG = root / "vera" / "chinook_approval_flag"

    def tearDown(self):
        td.CHINOOK_QUEUE_DIR = self._queue_dir
        td.CHINOOK_APPROVAL_FLAG = self._flag

    def test_missing_queue_file_fails(self):
        ok, detail = td.chinook_approve("2026-08-25")
        self.assertFalse(ok)
        self.assertIn("no queued", detail)
        self.assertFalse(td.CHINOOK_APPROVAL_FLAG.exists())

    def test_approve_writes_marker_and_flag(self):
        (td.CHINOOK_QUEUE_DIR / "2026-08-25.json").write_text("{}")
        ok, detail = td.chinook_approve("2026-08-25")
        self.assertTrue(ok)
        self.assertEqual(detail, "2026-08-25")
        self.assertTrue((td.CHINOOK_QUEUE_DIR / "2026-08-25.approved").exists())
        self.assertEqual(td.CHINOOK_APPROVAL_FLAG.read_text(), "2026-08-25")

    def test_none_date_defaults_to_today(self):
        today = datetime.now(ZoneInfo("America/Edmonton")).strftime("%Y-%m-%d")
        (td.CHINOOK_QUEUE_DIR / f"{today}.json").write_text("{}")
        ok, detail = td.chinook_approve(None)
        self.assertTrue(ok)
        self.assertEqual(detail, today)

    def test_weekly_missing_queue_file_fails(self):
        ok, detail = td.chinook_approve("weekly:2026-08-30")
        self.assertFalse(ok)
        self.assertIn("no queued weekly", detail)
        self.assertFalse(td.CHINOOK_APPROVAL_FLAG.exists())

    def test_weekly_approve_writes_weekly_prefixed_marker_and_flag(self):
        (td.CHINOOK_QUEUE_DIR / "weekly-2026-08-30.json").write_text("{}")
        ok, detail = td.chinook_approve("weekly:2026-08-30")
        self.assertTrue(ok)
        self.assertEqual(detail, "weekly 2026-08-30")
        self.assertTrue((td.CHINOOK_QUEUE_DIR / "weekly-2026-08-30.approved").exists())
        self.assertEqual(td.CHINOOK_APPROVAL_FLAG.read_text(), "weekly-2026-08-30")
        # daily's own file for the same date must be untouched — independent approvals
        self.assertFalse((td.CHINOOK_QUEUE_DIR / "2026-08-30.approved").exists())

    def test_weekly_no_date_defaults_to_today(self):
        today = datetime.now(ZoneInfo("America/Edmonton")).strftime("%Y-%m-%d")
        (td.CHINOOK_QUEUE_DIR / f"weekly-{today}.json").write_text("{}")
        ok, detail = td.chinook_approve("weekly:")
        self.assertTrue(ok)
        self.assertEqual(detail, f"weekly {today}")


if __name__ == "__main__":
    unittest.main()
