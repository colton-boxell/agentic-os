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
