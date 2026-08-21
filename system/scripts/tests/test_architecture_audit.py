"""
test_architecture_audit.py — Unit tests for architecture_audit.py.
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_architecture_audit.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import architecture_audit as aa  # noqa: E402


class TestCheckAgent(unittest.TestCase):

    def _rec(self, **overrides):
        rec = {
            "agent_id": "demo.scout",
            "learnings": "LEARNINGS.md",
            "script": None,
            "schedule": None,
        }
        rec.update(overrides)
        return rec

    def test_scheduled_agent_missing_idempotency_key_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/opt/data/agentic-os-root/workspace/scripts/demo.sh")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertIn("idempotency_key_missing", names)

    def test_scheduled_agent_with_idempotency_key_passes(self):
        rec = self._rec(schedule="0 6 * * *", script="/opt/data/agentic-os-root/workspace/scripts/demo.sh",
                         idempotency_key="natural key on ledger row")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertNotIn("idempotency_key_missing", names)

    def test_unscheduled_agent_does_not_require_idempotency_key(self):
        rec = self._rec()  # no schedule/script
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertNotIn("idempotency_key_missing", names)

    def test_scheduled_agent_missing_recovery_behavior_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         scale_bound="s")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("recovery_behavior_missing", [g["check"] for g in gaps])

    def test_scheduled_agent_invalid_recovery_behavior_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         scale_bound="s", recovery_behavior="hope_for_the_best")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("recovery_behavior_missing", [g["check"] for g in gaps])

    def test_scheduled_agent_missing_scale_bound_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         recovery_behavior="retry_safe")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("scale_bound_missing", [g["check"] for g in gaps])

    def test_autonomous_label_without_capability_flags(self):
        rec = self._rec()
        manifest_entry = {"authority": "autonomous_governed", "capabilities": ["market_research"]}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_autonomous_label_with_capability_passes(self):
        rec = self._rec()
        manifest_entry = {"authority": "autonomous_governed", "capabilities": ["external_action"]}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_advisory_authority_never_flags_capability_mismatch(self):
        rec = self._rec()
        manifest_entry = {"authority": "advisory", "capabilities": []}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_missing_learnings_field_flags(self):
        rec = self._rec(learnings=None)
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("learnings_missing", [g["check"] for g in gaps])

    def test_learnings_field_pointing_to_missing_file_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rec = self._rec(learnings="LEARNINGS.md")
            gaps = aa.check_agent(rec, manifest_entry={}, project_root=root)
            self.assertIn("learnings_missing", [g["check"] for g in gaps])

    def test_learnings_field_pointing_to_existing_file_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "LEARNINGS.md").write_text("# learnings\n")
            rec = self._rec(learnings="LEARNINGS.md")
            gaps = aa.check_agent(rec, manifest_entry={}, project_root=root)
            self.assertNotIn("learnings_missing", [g["check"] for g in gaps])

    def test_script_under_shared_scripts_dir_flags_extensible(self):
        rec = self._rec(script="/opt/data/agentic-os-root/system/scripts/shared_thing.py")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("script_in_shared_dir", [g["check"] for g in gaps])

    def test_script_under_project_dir_passes_extensible(self):
        rec = self._rec(script="/opt/data/agentic-os-root/workspace/scripts/demo.sh")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("script_in_shared_dir", [g["check"] for g in gaps])


class TestWriteGaps(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.gaps_path = Path(self.tmp.name) / "architecture_gaps.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_gap_appends_open_record(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 1, "already_open": 0, "closed": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["status"], "open")
        self.assertEqual(record["attempts"], 0)

    def test_rerunning_same_gap_does_not_duplicate(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        aa.write_gaps("demo", gaps, self.gaps_path)
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 0, "already_open": 1, "closed": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)

    def test_closed_gap_can_reopen(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        aa.write_gaps("demo", gaps, self.gaps_path)
        # Simulate closure
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[0])
        record["status"] = "closed"
        record["closed_commit"] = "abc123"
        self.gaps_path.write_text(json.dumps(record) + "\n")
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 1, "already_open": 0, "closed": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 2)

    def test_escalated_gap_is_not_reopened(self):
        # An escalated gap (3-attempt cap reached) must stay a human's
        # problem — a later audit pass re-finding the identical gap must
        # NOT append a brand-new attempts:0/status:open record, or the cap
        # is really "3 attempts per audit pass, forever" instead of a cap.
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        aa.write_gaps("demo", gaps, self.gaps_path)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[0])
        record["status"] = "escalated"
        record["attempts"] = 3
        record["escalation_reason"] = "denied/escalated 3x"
        self.gaps_path.write_text(json.dumps(record) + "\n")

        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 0, "already_open": 1, "closed": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["status"], "escalated")
        self.assertEqual(record["attempts"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
