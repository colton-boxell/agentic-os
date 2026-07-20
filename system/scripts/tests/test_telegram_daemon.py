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


if __name__ == "__main__":
    unittest.main()
