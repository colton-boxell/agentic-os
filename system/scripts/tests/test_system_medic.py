"""
test_system_medic.py — Unit tests for system_medic.py.
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_system_medic.py -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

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

    def test_multi_agent_project_yaml_has_no_fixer(self):
        multi_root = Path(self.tmp.name) / "multi"
        multi_root.mkdir()
        (multi_root / "PROJECT.yaml").write_text(
            "name: multi\nagents:\n  - agent_id: multi.scout\n"
            "  - agent_id: multi.writer\n"
        )
        gap = {"project": "multi", "tenet": "idempotent",
               "check": "idempotency_key_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, multi_root)
        self.assertIsNone(diff)


class TestRunMedicCycle(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "system" / "policies").mkdir(parents=True)
        # Real bus schema, so an escalation cycle can validate+deliver its
        # bus memo to system/bus/board/inbox/ the same way it would in prod.
        real_schema = _SCRIPTS.parent / "bus" / "schema.json"
        (self.os_root / "system" / "bus" / "schema.json").write_text(real_schema.read_text())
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


    def test_exception_in_one_record_does_not_lose_other_records_bookkeeping(self):
        # A malformed PROJECT.yaml for one gap in a batch must not discard
        # _write_gap_lines's bookkeeping for the OTHER gap processed earlier
        # (or later) in the same cycle.
        broken_root = self.os_root / "workspace" / "broken"
        broken_root.mkdir(parents=True)
        (broken_root / "PROJECT.yaml").write_text("name: [unclosed\n")
        gap_broken = {"project": "broken", "tenet": "idempotent", "check": "idempotency_key_missing",
                      "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
                      "status": "open"}
        gap_demo = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                    "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
                    "status": "open"}
        self.gaps_path.write_text(json.dumps(gap_broken) + "\n" + json.dumps(gap_demo) + "\n")

        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")

        self.assertEqual(result["denied_or_escalated"], 2)
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 2)
        rec_broken = json.loads(lines[0])
        rec_demo = json.loads(lines[1])
        self.assertEqual(rec_broken["attempts"], 1)
        self.assertIn("error", rec_broken["escalation_reason"])
        # The second (valid) record's bookkeeping must still have advanced,
        # even though the first record raised yaml.YAMLError.
        self.assertEqual(rec_demo["attempts"], 1)
        self.assertEqual(rec_demo["status"], "open")

    def test_new_escalation_delivers_bus_memo_to_board(self):
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 2,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")

        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")

        self.assertEqual(result["escalated_final"], 1)
        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        msg = json.loads(files[0].read_text())
        self.assertEqual(msg["from"], "devops.medic")
        self.assertEqual(msg["to"], "board")
        self.assertEqual(msg["type"], "memo")
        self.assertIn("demo/idempotency_key_missing", msg["body"])

    def test_no_new_escalation_sends_no_bus_message(self):
        # Default fixture gap has attempts:0 -- a single denial leaves it
        # open (attempts:1), nowhere near the cap, so nothing escalates.
        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")

        self.assertEqual(result["escalated_final"], 0)
        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        self.assertFalse(inbox.exists() and list(inbox.glob("*.json")))


class TestApplyDiffRealGit(unittest.TestCase):
    """Exercises the real `git apply` / `git add` / `git commit` sequence in
    `_apply_diff` — the earlier tests all mock `_apply_diff`, which hid the
    `git add -A` bug (C1) that could sweep unrelated dirty files into an
    autonomous repair commit."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo_root = Path(self.tmp.name) / "repo"
        (self.repo_root / "workspace" / "demo").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=self.repo_root, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"],
                       cwd=self.repo_root, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo_root, check=True)
        self.project_yaml = self.repo_root / "workspace" / "demo" / "PROJECT.yaml"
        self.project_yaml.write_text(
            "name: demo\nagent_id: demo.scout\nschedule: \"0 6 * * *\"\n"
            "script: /opt/data/agentic-os-root/workspace/scripts/demo.sh\n"
        )
        # An unrelated dirty file present at repair time — must NOT be
        # swept into the repair commit.
        (self.repo_root / "unrelated.txt").write_text("dirty\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo_root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=self.repo_root, check=True)
        (self.repo_root / "unrelated.txt").write_text("dirty again, uncommitted\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_apply_diff_stages_only_the_target_file(self):
        gap = {"project": "demo", "tenet": "idempotent",
               "check": "idempotency_key_missing", "detail": "x"}
        project_root = self.repo_root / "workspace" / "demo"
        diff_text = system_medic.draft_fix(gap, project_root)
        self.assertIsNotNone(diff_text)

        target_rel = "workspace/demo/PROJECT.yaml"
        commit = system_medic._apply_diff(diff_text, self.repo_root, target_rel)

        changed = subprocess.run(
            ["git", "show", "--stat", "--format=", commit], cwd=self.repo_root,
            check=True, capture_output=True, text=True,
        ).stdout
        changed_files = [l.split("|")[0].strip() for l in changed.splitlines() if "|" in l]
        self.assertEqual(changed_files, [target_rel])

        # unrelated.txt's uncommitted edit must still be sitting dirty —
        # never staged or committed by the repair.
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo_root,
                                check=True, capture_output=True, text=True).stdout
        self.assertIn("unrelated.txt", status)

        # Bonus: the empirical cross-module contract — re-run the real
        # audit check against the repaired file and confirm the gap closed.
        sys.path.insert(0, str(_SCRIPTS))
        import architecture_audit  # noqa: E402
        rec = yaml.safe_load(self.project_yaml.read_text())
        gaps_after = architecture_audit.check_agent(rec, {}, project_root)
        self.assertFalse(
            any(g["check"] == "idempotency_key_missing" for g in gaps_after))


class TestSweepRuntimeFailures(unittest.TestCase):
    """The events.jsonl run_end/outcome=error sweep — the signal every
    common.sh-sourcing script already emits on crash, that nothing in the OS
    read before this (chinook_daily's 2026-09-01 crash sat unalerted)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "data" / "vera").mkdir(parents=True)
        real_schema = _SCRIPTS.parent / "bus" / "schema.json"
        (self.os_root / "system" / "bus" / "schema.json").write_text(real_schema.read_text())
        self.events_path = self.os_root / "system" / "logs" / "events.jsonl"
        self.manifest = {
            "agents": {
                "engineering.chinook_editor": {
                    "automation": {
                        "script": "/opt/data/agentic-os-root/workspace/scripts/chinook_daily.sh",
                        "log": "system/logs/engineering.chinook_editor.log",
                    }
                },
                "unscheduled.agent": {},  # no automation.script -> never a build target
            }
        }
        (self.os_root / "system" / "logs" / "engineering.chinook_editor.log").write_text(
            "Traceback (most recent call last):\nRuntimeError: boom\n"
        )
        os.environ["OS_ROOT"] = str(self.os_root)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def _write_event(self, agent, outcome="error", op="run_end"):
        with self.events_path.open("a") as f:
            f.write(json.dumps({"ts": "2026-09-01T06:20:32-06:00", "agent": agent,
                                 "op": op, "outcome": outcome}) + "\n")

    def test_first_sweep_alerts_and_advances_offset(self):
        self._write_event("engineering.chinook_editor")
        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["alerted"], ["engineering.chinook_editor"])

        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        msg = json.loads(files[0].read_text())
        self.assertIn("engineering.chinook_editor", msg["body"])

        state = json.loads((self.os_root / "data" / "secops" /
                            "medic_runtime_state.json").read_text())
        self.assertEqual(state["offset"], self.events_path.stat().st_size)

    def test_second_sweep_with_no_new_events_alerts_nothing(self):
        self._write_event("engineering.chinook_editor")
        system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        for f in inbox.glob("*.json"):
            f.unlink()

        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["alerted"], [])
        self.assertEqual(list(inbox.glob("*.json")), [])

    def test_agent_already_alerted_within_24h_is_suppressed(self):
        self._write_event("engineering.chinook_editor")
        self._write_event("engineering.chinook_editor")  # two failures, same cycle
        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["alerted"], ["engineering.chinook_editor"])

        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        for f in inbox.glob("*.json"):
            f.unlink()
        self._write_event("engineering.chinook_editor")  # a new failure, same day

        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["alerted"], [])
        self.assertEqual(list(inbox.glob("*.json")), [])

    def test_first_failure_writes_one_repair_build_flag(self):
        self._write_event("engineering.chinook_editor")
        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["build_target"], "engineering.chinook_editor")

        flag_path = self.os_root / "data" / "vera" / "medic_repair_build_flag"
        self.assertTrue(flag_path.exists())
        self.assertIn("engineering.chinook_editor", flag_path.read_text())
        self.assertIn("RuntimeError: boom", flag_path.read_text())

    def test_second_failing_agent_same_day_gets_no_second_build(self):
        self._write_event("engineering.chinook_editor")
        system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        flag_path = self.os_root / "data" / "vera" / "medic_repair_build_flag"
        flag_path.unlink()  # simulate the daemon having consumed it

        # A different, still-unattempted agent fails later the same day —
        # daily cap must block a second build even though this agent has
        # never had one.
        self.manifest["agents"]["another.agent"] = {
            "automation": {"script": "x.sh", "log": "system/logs/another.agent.log"}
        }
        (self.os_root / "system" / "logs" / "another.agent.log").write_text("err\n")
        self._write_event("another.agent")

        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertIn("another.agent", result["alerted"])
        self.assertIsNone(result["build_target"])
        self.assertFalse(flag_path.exists())

    def test_agent_with_build_already_attempted_is_alerted_but_not_rebuilt(self):
        self._write_event("engineering.chinook_editor")
        system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        state_path = self.os_root / "data" / "secops" / "medic_runtime_state.json"
        state = json.loads(state_path.read_text())
        # Simulate a new day (cap is global-per-day, attempted is per-agent)
        # and an alert old enough to be past the 24h suppression window.
        state["last_build_date"] = "2000-01-01"
        state["alerted"]["engineering.chinook_editor"] = "2000-01-01T00:00:00-06:00"
        state_path.write_text(json.dumps(state))
        (self.os_root / "data" / "vera" / "medic_repair_build_flag").unlink()

        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        for f in inbox.glob("*.json"):
            f.unlink()
        self._write_event("engineering.chinook_editor")

        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertIn("engineering.chinook_editor", result["alerted"])
        self.assertIsNone(result["build_target"])

    def test_unscheduled_agent_is_alerted_but_never_a_build_target(self):
        self._write_event("unscheduled.agent")
        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertEqual(result["alerted"], ["unscheduled.agent"])
        self.assertIsNone(result["build_target"])
        self.assertFalse((self.os_root / "data" / "vera" /
                          "medic_repair_build_flag").exists())

    def test_a_queued_unconsumed_flag_is_never_clobbered(self):
        flag_path = self.os_root / "data" / "vera" / "medic_repair_build_flag"
        flag_path.parent.mkdir(parents=True, exist_ok=True)
        flag_path.write_text("earlier unconsumed request")
        self._write_event("engineering.chinook_editor")

        result = system_medic.sweep_runtime_failures(self.os_root, self.manifest)
        self.assertIsNone(result["build_target"])
        self.assertEqual(flag_path.read_text(), "earlier unconsumed request")


class TestSweepTriggerFrequency(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "vera").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "data" / "vera").mkdir(parents=True)
        real_schema = _SCRIPTS.parent / "bus" / "schema.json"
        (self.os_root / "system" / "bus" / "schema.json").write_text(real_schema.read_text())
        self.vera_log = self.os_root / "system" / "logs" / "vera.log"
        self.rules_path = self.os_root / "system" / "vera" / "rules.yaml"
        os.environ["OS_ROOT"] = str(self.os_root)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def _write_rules(self, rules):
        self.rules_path.write_text(yaml.dump({"rules": rules}))

    def _append_pass(self, fired_rule_ids):
        lines = ["[2026-09-02 22:00:02] [INFO] [vera] === vera start ==="]
        for rid in fired_rule_ids:
            lines.append(f"[2026-09-02 22:00:02] [INFO] [vera] [{rid}] trigger_script — reason")
        lines.append("[2026-09-02 22:00:16] [INFO] [vera] === vera end ===")
        with self.vera_log.open("a") as f:
            f.write("\n".join(lines) + "\n")

    def test_below_min_samples_never_flags(self):
        self._write_rules([
            {"id": "secops_inbox_pending", "priority": 7,
             "trigger": {"type": "file_nonempty", "path": "system/bus/secops/inbox"},
             "action": {"type": "trigger_script", "script": "x.sh"}, "reason": "r"}
        ])
        for _ in range(5):
            self._append_pass(["secops_inbox_pending"])
        result = system_medic.sweep_trigger_frequency(self.os_root)
        self.assertEqual(result["flagged"], [])

    def test_rule_firing_every_pass_is_flagged(self):
        self._write_rules([
            {"id": "secops_inbox_pending", "priority": 7,
             "trigger": {"type": "file_nonempty", "path": "system/bus/secops/inbox"},
             "action": {"type": "trigger_script", "script": "x.sh"}, "reason": "r"}
        ])
        for _ in range(25):
            self._append_pass(["secops_inbox_pending"])
        result = system_medic.sweep_trigger_frequency(self.os_root)
        self.assertEqual(result["flagged"], ["secops_inbox_pending"])

        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertIn("secops_inbox_pending", json.loads(files[0].read_text())["body"])

    def test_rule_firing_rarely_is_not_flagged(self):
        self._write_rules([
            {"id": "pending_registration", "priority": 8,
             "trigger": {"type": "file_nonempty", "path": "system/pending_registration.json"},
             "action": {"type": "brief_flag", "message": "m"}, "reason": "r"}
        ])
        for i in range(25):
            self._append_pass(["pending_registration"] if i == 0 else [])
        result = system_medic.sweep_trigger_frequency(self.os_root)
        self.assertEqual(result["flagged"], [])

    def test_non_file_nonempty_rules_are_never_watched(self):
        self._write_rules([
            {"id": "bus_routing", "priority": 10,
             "trigger": {"type": "state_age", "state_key": "k", "max_age_hours": 1},
             "action": {"type": "hermes_workflow", "workflow": "w"}, "reason": "r"}
        ])
        for _ in range(25):
            self._append_pass(["bus_routing"])
        result = system_medic.sweep_trigger_frequency(self.os_root)
        self.assertEqual(result["flagged"], [])

    def test_second_sweep_only_reads_new_passes_and_suppresses_realert(self):
        self._write_rules([
            {"id": "secops_inbox_pending", "priority": 7,
             "trigger": {"type": "file_nonempty", "path": "system/bus/secops/inbox"},
             "action": {"type": "trigger_script", "script": "x.sh"}, "reason": "r"}
        ])
        for _ in range(25):
            self._append_pass(["secops_inbox_pending"])
        system_medic.sweep_trigger_frequency(self.os_root)

        inbox = self.os_root / "system" / "bus" / "board" / "inbox"
        for f in inbox.glob("*.json"):
            f.unlink()

        self._append_pass(["secops_inbox_pending"])  # one more, still 100%
        result = system_medic.sweep_trigger_frequency(self.os_root)
        self.assertEqual(result["flagged"], [])  # suppressed within 24h
        self.assertEqual(list(inbox.glob("*.json")), [])

        state = json.loads((self.os_root / "data" / "secops" /
                            "medic_trigger_freq_state.json").read_text())
        self.assertEqual(state["offset"], self.vera_log.stat().st_size)
        self.assertEqual(len(state["history"]["secops_inbox_pending"]), 26)


if __name__ == "__main__":
    unittest.main(verbosity=2)
