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
        # Saturday of W30 (2026-07-25) should resolve to next week (W31),
        # matching generate_meal_plan.sh's "today + 7 days" target.
        label, path = sw.resolve_week_path("/base", today=date(2026, 7, 25))
        self.assertEqual(label, "2026-W31")
        self.assertEqual(path, Path("/base/weekly/week_2026_W31.md"))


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


if __name__ == "__main__":
    unittest.main()
