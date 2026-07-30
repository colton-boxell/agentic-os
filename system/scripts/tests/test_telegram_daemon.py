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


class TestApproveOutreach(unittest.TestCase):
    def setUp(self):
        self.sent = []
        td.send_message = lambda token, chat_id, text: self.sent.append((chat_id, text)) or True
        root = Path(tempfile.mkdtemp())
        self._pending = td.OUTREACH_PENDING
        self._approved = td.OUTREACH_APPROVED
        td.OUTREACH_PENDING = root / "pending"
        td.OUTREACH_APPROVED = root / "approved"
        td.OUTREACH_PENDING.mkdir(parents=True)
        self.ctx = {
            "token": "T",
            "allowed": {123},
            "memory": tl.ChatMemory(root / "c.json"),
            "builder": None,
        }

    def tearDown(self):
        td.OUTREACH_PENDING = self._pending
        td.OUTREACH_APPROVED = self._approved

    def test_approve_outreach_moves_file(self):
        (td.OUTREACH_PENDING / "outreach_sparks_ltd.md").write_text("draft body")
        td.handle_message(_msg("approve outreach sparks_ltd"), self.ctx)
        self.assertFalse((td.OUTREACH_PENDING / "outreach_sparks_ltd.md").exists())
        self.assertTrue((td.OUTREACH_APPROVED / "outreach_sparks_ltd.md").exists())
        self.assertIn("approved outreach", self.sent[-1][1])

    def test_approve_outreach_matches_stem_without_prefix(self):
        (td.OUTREACH_PENDING / "outreach_sparks_ltd.md").write_text("draft body")
        td.handle_message(_msg("approve outreach outreach_sparks_ltd"), self.ctx)
        self.assertTrue((td.OUTREACH_APPROVED / "outreach_sparks_ltd.md").exists())

    def test_approve_outreach_missing_file_reports_failure(self):
        td.handle_message(_msg("approve outreach nonexistent"), self.ctx)
        self.assertIn("no pending outreach draft", self.sent[-1][1])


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
        self._stub_git(bm)
        bm._invoke_claude = lambda request, cwd: (0, "made the change")
        bm.start("do a thing", 1, "T")
        for _ in range(50):
            if not bm.is_running():
                break
            threading.Event().wait(0.1)
        joined = "\n".join(self.sent)
        self.assertIn("tg-build/", joined)


if __name__ == "__main__":
    unittest.main()
