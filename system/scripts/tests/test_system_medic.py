"""
test_system_medic.py — Unit tests for system_medic.py.
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_system_medic.py -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import system_medic  # noqa: E402


class TestDraftFix(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project_root = Path(self.tmp.name) / "demo"
        self.project_root.mkdir()
        (self.project_root / "PROJECT.yaml").write_text(
            "name: demo\nagent_id: demo.scout\nschedule: \"0 6 * * *\"\n"
            "script: /opt/data/agentic-os-root/workspace/scripts/demo.sh\n"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_idempotency_key_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "idempotent",
               "check": "idempotency_key_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIsNotNone(diff)
        self.assertIn("+++ b/workspace/demo/PROJECT.yaml", diff)
        self.assertIn("idempotency_key:", diff)

    def test_recovery_behavior_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "self_healing",
               "check": "recovery_behavior_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIn("recovery_behavior: retry_safe", diff)

    def test_scale_bound_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "scalable",
               "check": "scale_bound_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIn("scale_bound:", diff)

    def test_unknown_check_has_no_fixer(self):
        gap = {"project": "demo", "tenet": "extensible",
               "check": "script_in_shared_dir", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIsNone(diff)


class TestRunMedicCycle(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "system" / "policies").mkdir(parents=True)
        (self.os_root / "data" / "secops" / "self_modify").mkdir(parents=True)
        (self.os_root / "workspace" / "demo").mkdir(parents=True)
        (self.os_root / "workspace" / "demo" / "PROJECT.yaml").write_text(
            "name: demo\nagent_id: demo.scout\nschedule: \"0 6 * * *\"\n"
            "script: /opt/data/agentic-os-root/workspace/scripts/demo.sh\n"
        )
        manifest = {"agents": {"demo.scout": {"capabilities": [], "name": "Scout"}}}
        (self.os_root / "system" / "manifest.json").write_text(json.dumps(manifest))
        (self.os_root / "system" / "policies" / "action_allowlist.yaml").write_text(
            "allowlist:\n"
            "  - action_class: self_modify\n"
            "    platform: internal\n"
            "    max_value_usd: 0\n"
            "    added_by: board\n"
        )
        self.gaps_path = self.os_root / "system" / "logs" / "architecture_gaps.jsonl"
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        os.environ["OS_ROOT"] = str(self.os_root)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def test_approved_repair_applies_and_closes_gap(self):
        with patch.object(system_medic, "_review", return_value={"decision": "approved"}), \
             patch.object(system_medic, "_apply_diff", return_value="fakecommit123"):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["applied"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "closed")
        self.assertEqual(record["closed_commit"], "fakecommit123")

    def test_denied_repair_increments_attempts_and_stays_open(self):
        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["denied_or_escalated"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "open")
        self.assertEqual(record["attempts"], 1)

    def test_third_denial_escalates_final(self):
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 2,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["escalated_final"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "escalated")

    def test_gap_with_no_known_fixer_escalates_immediately_without_gate_call(self):
        gap = {"project": "demo", "tenet": "extensible", "check": "script_in_shared_dir",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review") as mock_review:
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        mock_review.assert_not_called()
        self.assertEqual(result["escalated_final"], 1)

    def test_closed_gap_is_skipped(self):
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "closed", "closed_commit": "abc"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review") as mock_review:
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        mock_review.assert_not_called()
        self.assertEqual(result, {"applied": 0, "denied_or_escalated": 0, "escalated_final": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
