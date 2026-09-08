"""test_telegram_lib.py — helpers for the Telegram Hermes daemon."""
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

    def test_approve_no_longer_matches_mid_sentence(self):
        # regression (2026-09-07): _REPLY_RE used to .search() anywhere in
        # the message, so ordinary chat mentioning "approve <id>" mid-sentence
        # silently fired a real board verdict. Now anchored to the start.
        # Note: this does NOT fix a two-word message that happens to start
        # with "no "/"approve " (e.g. "no worries") — that's indistinguishable
        # from a real "no <id>" command by pattern alone and was out of scope
        # for the anchoring fix; only mid-sentence false positives are fixed.
        self.assertEqual(
            tl.classify("I think we should approve req-123 tomorrow")[0],
            "chat",
        )

    def test_approve_trailing_text_falls_through_to_chat(self):
        self.assertEqual(tl.classify("approve listing-001 please")[0], "chat")

    def test_merge_build_branch(self):
        self.assertEqual(tl.classify("merge tg-build/20260807T213000"),
                         ("merge", "tg-build/20260807T213000"))

    def test_discard_build_branch(self):
        self.assertEqual(tl.classify("discard tg-build/20260807T213000"),
                         ("discard", "tg-build/20260807T213000"))

    def test_merge_non_build_branch_falls_through_to_chat(self):
        # only tg-build/* is a recognized merge target; anything else is just chat
        self.assertEqual(tl.classify("merge main")[0], "chat")

    def test_chinook_approve_no_date_defaults_to_none(self):
        self.assertEqual(tl.classify("approve chinook"), ("chinook_approve", None))

    def test_chinook_approve_with_date(self):
        self.assertEqual(tl.classify("approve chinook 2026-08-25"),
                         ("chinook_approve", "2026-08-25"))

    def test_chinook_no(self):
        self.assertEqual(tl.classify("no chinook"), ("chinook_no", None))

    def test_chinook_approve_case_insensitive(self):
        self.assertEqual(tl.classify("APPROVE CHINOOK")[0], "chinook_approve")

    def test_chinook_approve_not_swallowed_by_generic_approve(self):
        # regression: generic _REPLY_RE would otherwise match "chinook" as an
        # ordinary board approve payload
        kind, payload = tl.classify("approve chinook")
        self.assertEqual(kind, "chinook_approve")
        self.assertNotEqual(payload, "chinook")

    def test_chinook_approve_weekly_no_date(self):
        self.assertEqual(tl.classify("approve chinook weekly"),
                         ("chinook_approve", "weekly:"))

    def test_chinook_approve_weekly_with_date(self):
        self.assertEqual(tl.classify("approve chinook weekly 2026-08-30"),
                         ("chinook_approve", "weekly:2026-08-30"))

    def test_chinook_no_weekly(self):
        self.assertEqual(tl.classify("no chinook weekly"), ("chinook_no", "weekly:"))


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


class TestChatMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "ctx.json"

    def test_append_and_render_roundtrip(self):
        mem = tl.ChatMemory(self.tmp)
        mem.append(42, "user", "hi")
        mem.append(42, "bot", "hello there")
        self.assertEqual(mem.render(42), "User: hi\nAssistant: hello there\n")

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
        p = tl.build_hermes_prompt("User: hi\nAssistant: hey\n", "and now?")
        self.assertIn("User: hi", p)
        self.assertIn("and now?", p)


if __name__ == "__main__":
    unittest.main()
