import json, os, time, pytest
from unittest.mock import patch
from pathlib import Path

# Add parent dir to path so we can import orchestrator
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

import orchestrator as orch


def make_os_root(tmp_path):
    """Create minimal agentic-os-root skeleton for testing."""
    root = tmp_path / "agentic-os-root"
    (root / "system" / "vera").mkdir(parents=True)
    (root / "system" / "logs").mkdir(parents=True)
    (root / "data" / "audit").mkdir(parents=True)
    (root / "memory" / "vectors").mkdir(parents=True)
    (root / "system").mkdir(exist_ok=True)
    # minimal manifest
    manifest = {
        "agents": {
            "sales.analyst": {
                "project": "sales",
                "automation": {"log": "system/logs/sales_scout_run.log"}
            }
        }
    }
    (root / "system" / "manifest.json").write_text(json.dumps(manifest))
    return str(root)


def test_load_vera_state_returns_defaults_when_missing(tmp_path):
    root = make_os_root(tmp_path)
    state = orch.load_vera_state(root)
    assert state["last_pass"] is None
    assert state["audit_last_processed"] is None
    assert state["last_synthesis"] is None
    assert state["last_health_report"] is None
    assert state["throttle"] == {}


def test_save_and_load_vera_state_roundtrip(tmp_path):
    root = make_os_root(tmp_path)
    data = {
        "last_pass": 1234567890.0,
        "audit_last_processed": 1234567800.0,
        "last_synthesis": None,
        "last_health_report": None,
        "throttle": {"sales.analyst": 1234567000.0},
        "triggers_issued": []
    }
    orch.save_vera_state(root, data)
    loaded = orch.load_vera_state(root)
    assert loaded["last_pass"] == 1234567890.0
    assert loaded["throttle"]["sales.analyst"] == 1234567000.0


def test_sense_returns_system_state(tmp_path):
    root = make_os_root(tmp_path)
    state = orch.sense(root)
    assert isinstance(state, orch.SystemState)
    assert "sales.analyst" in state.agents
    assert state.agents["sales.analyst"].last_outcome in ("success", "failure", "unknown")


def test_sense_detects_pending_registration(tmp_path):
    root = make_os_root(tmp_path)
    pending = {"projects": ["curiosity_physics"], "generated_at": "2026-06-24"}
    (Path(root) / "system" / "pending_registration.json").write_text(json.dumps(pending))
    state = orch.sense(root)
    assert state.pending_registration_nonempty is True


def test_sense_survives_malformed_manifest(tmp_path):
    root = make_os_root(tmp_path)
    (Path(root) / "system" / "manifest.json").write_text("{not valid json")
    state = orch.sense(root)
    assert state.agents == {}


def test_sense_no_pending_registration(tmp_path):
    root = make_os_root(tmp_path)
    state = orch.sense(root)
    assert state.pending_registration_nonempty is False


def test_sense_reads_audit_flag(tmp_path):
    root = make_os_root(tmp_path)
    flag = Path(root) / "data" / "audit" / ".last_run"
    flag.write_text("2026-06-24")
    state = orch.sense(root)
    assert state.audit_last_run is not None


def test_sense_consecutive_failures_from_log(tmp_path):
    root = make_os_root(tmp_path)
    log = Path(root) / "system" / "logs" / "sales_scout_run.log"
    log.write_text(
        "[2026-06-24 10:00:00] [INFO] === sales_scout_run start ===\n"
        "[2026-06-24 10:01:00] [ERROR] hermes returned empty response\n"
        "[2026-06-24 10:30:00] [INFO] === sales_scout_run start ===\n"
        "[2026-06-24 10:31:00] [ERROR] hermes returned empty response\n"
        "[2026-06-24 11:00:00] [INFO] === sales_scout_run start ===\n"
        "[2026-06-24 11:01:00] [ERROR] hermes returned empty response\n"
    )
    state = orch.sense(root)
    assert state.agents["sales.analyst"].consecutive_failures == 3


# ── Task 3: Rules Engine Tests ────────────────────────────────────────────────

import yaml


def make_state(tmp_path, **overrides):
    """Build a minimal SystemState for testing."""
    agents = overrides.pop("agents", {
        "sales.analyst": orch.AgentState(
            agent_id="sales.analyst",
            last_run=time.time() - 90000,  # 25h ago
            last_outcome="success",
            output_age_seconds=90000,
            consecutive_failures=0,
        )
    })
    return orch.SystemState(
        agents=agents,
        vector_index_age_hours=overrides.pop("vector_index_age_hours", 1.0),
        pending_registration_nonempty=overrides.pop("pending_registration_nonempty", False),
        audit_last_run=overrides.pop("audit_last_run", None),
        current_time=time.time(),
        vera_state=overrides.pop("vera_state", dict(orch.DEFAULT_VERA_STATE)),
    )


def write_rules(tmp_path, rules: list) -> str:
    root = make_os_root(tmp_path)
    vera_dir = Path(root) / "system" / "vera"
    vera_dir.mkdir(parents=True, exist_ok=True)
    (vera_dir / "rules.yaml").write_text(yaml.dump({"rules": rules}))
    return root


def test_load_rules_returns_list(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "test_rule", "priority": 1,
         "trigger": {"type": "file_nonempty", "path": "system/pending_registration.json"},
         "action": {"type": "brief_flag", "message": "test"},
         "reason": "test rule"}
    ])
    rules = orch.load_rules(root)
    assert len(rules) == 1
    assert rules[0]["id"] == "test_rule"


def test_decide_triggers_on_pending_registration(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "pending_registration", "priority": 6,
         "trigger": {"type": "file_nonempty", "path": "system/pending_registration.json"},
         "action": {"type": "brief_flag", "message": "Unregistered projects detected"},
         "reason": "Pending registrations need human attention"}
    ])
    pending = Path(root) / "system" / "pending_registration.json"
    pending.write_text(json.dumps({"projects": ["foo"]}))
    state = make_state(tmp_path, pending_registration_nonempty=True)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert any(a.id == "pending_registration" for a in actions)


def test_file_nonempty_on_empty_directory_does_not_fire(tmp_path):
    # Regression: file_nonempty's fallback (path.stat().st_size > 2) treats a
    # directory's block size as "nonempty" forever, since it's never <= 2 —
    # this made secops_inbox_pending fire on every Vera pass regardless of
    # whether system/bus/secops/inbox/ actually had anything in it.
    root = write_rules(tmp_path, [
        {"id": "dir_rule", "priority": 6,
         "trigger": {"type": "file_nonempty", "path": "system/bus/secops/inbox"},
         "action": {"type": "brief_flag", "message": "test"},
         "reason": "test"}
    ])
    inbox = Path(root) / "system" / "bus" / "secops" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    state = make_state(tmp_path, pending_registration_nonempty=False)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert not any(a.id == "dir_rule" for a in actions)


def test_file_nonempty_on_nonempty_directory_fires(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "dir_rule", "priority": 6,
         "trigger": {"type": "file_nonempty", "path": "system/bus/secops/inbox"},
         "action": {"type": "brief_flag", "message": "test"},
         "reason": "test"}
    ])
    inbox = Path(root) / "system" / "bus" / "secops" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / "req.json").write_text("{}")
    state = make_state(tmp_path, pending_registration_nonempty=False)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert any(a.id == "dir_rule" for a in actions)


def test_decide_no_action_when_trigger_not_met(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "pending_registration", "priority": 6,
         "trigger": {"type": "file_nonempty", "path": "system/pending_registration.json"},
         "action": {"type": "brief_flag", "message": "test"},
         "reason": "test"}
    ])
    state = make_state(tmp_path, pending_registration_nonempty=False)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert len(actions) == 0


def test_decide_triggers_audit_learnings_when_flag_newer(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "audit_learnings", "priority": 2,
         "trigger": {"type": "flag_newer_than_state",
                     "flag": "data/audit/.last_run",
                     "state_key": "audit_last_processed"},
         "action": {"type": "hermes_workflow", "workflow": "learnings_routing"},
         "reason": "Audit findings unprocessed"}
    ])
    audit_flag = Path(root) / "data" / "audit" / ".last_run"
    audit_flag.write_text("2026-06-24")
    vera_state = {**orch.DEFAULT_VERA_STATE, "audit_last_processed": None}
    state = make_state(tmp_path,
                       audit_last_run=audit_flag.stat().st_mtime,
                       vera_state=vera_state)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert any(a.id == "audit_learnings" for a in actions)


def test_decide_skips_audit_when_already_processed(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "audit_learnings", "priority": 2,
         "trigger": {"type": "flag_newer_than_state",
                     "flag": "data/audit/.last_run",
                     "state_key": "audit_last_processed"},
         "action": {"type": "hermes_workflow", "workflow": "learnings_routing"},
         "reason": "Audit findings unprocessed"}
    ])
    audit_flag = Path(root) / "data" / "audit" / ".last_run"
    audit_flag.write_text("2026-06-24")
    flag_mtime = audit_flag.stat().st_mtime
    vera_state = {**orch.DEFAULT_VERA_STATE, "audit_last_processed": flag_mtime + 1}
    state = make_state(tmp_path, audit_last_run=flag_mtime, vera_state=vera_state)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert not any(a.id == "audit_learnings" for a in actions)


def test_decide_skips_throttled_agent(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "sales_scout_stale", "priority": 3,
         "trigger": {"type": "data_stale",
                     "path": "data/sales/top_roles_today.md",
                     "max_age_hours": 25},
         "action": {"type": "trigger_script",
                    "script": "/opt/data/agentic-os-root/workspace/scripts/sales_scout_run.sh",
                    "agent": "sales.analyst"},
         "reason": "Scout output stale",
         "throttle_minutes": 30}
    ])
    # create stale file
    stale_file = Path(root) / "data" / "sales" / "top_roles_today.md"
    stale_file.parent.mkdir(parents=True, exist_ok=True)
    stale_file.write_text("old data")
    os.utime(stale_file, (time.time() - 90000, time.time() - 90000))
    # mark as recently throttled
    vera_state = {**orch.DEFAULT_VERA_STATE,
                  "throttle": {"sales.analyst": time.time() - 60}}  # 1 min ago
    state = make_state(tmp_path, vera_state=vera_state)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert not any(a.id == "sales_scout_stale" for a in actions)


def test_decide_agent_failure_triggers_diagnosis(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "agent_failure", "priority": 1,
         "trigger": {"type": "log_failure", "consecutive": 3},
         "action": {"type": "hermes_workflow", "workflow": "failure_diagnosis"},
         "reason": "Agent failed 3 consecutive times"}
    ])
    failing_agent = orch.AgentState(
        agent_id="sales.analyst",
        last_run=time.time() - 3600,
        last_outcome="failure",
        output_age_seconds=3600,
        consecutive_failures=3,
    )
    state = make_state(tmp_path, agents={"sales.analyst": failing_agent})
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert any(a.id == "agent_failure" for a in actions)
    # params must identify the failing agent
    failure_actions = [a for a in actions if a.id == "agent_failure"]
    assert failure_actions[0].params.get("agent_id") == "sales.analyst"


# ── Task 4: Action Executor Tests ─────────────────────────────────────────────

def test_write_brief_flag_creates_file(tmp_path):
    root = make_os_root(tmp_path)
    orch.write_brief_flag(root, "test message")
    flags_path = Path(root) / "system" / "vera" / "brief_flags.json"
    assert flags_path.exists()
    data = json.loads(flags_path.read_text())
    assert "test message" in data["flags"]
    assert "generated_at" in data


def test_write_brief_flag_appends(tmp_path):
    root = make_os_root(tmp_path)
    orch.write_brief_flag(root, "message one")
    orch.write_brief_flag(root, "message two")
    flags_path = Path(root) / "system" / "vera" / "brief_flags.json"
    data = json.loads(flags_path.read_text())
    assert len(data["flags"]) == 2


def test_append_to_md_creates_entry(tmp_path):
    md_file = tmp_path / "MEMORY.md"
    md_file.write_text("# Memory\n")
    orch.append_to_md(str(md_file), "## Test Entry", "- line one\n- line two")
    content = md_file.read_text()
    assert "## Test Entry" in content
    assert "line one" in content


def test_act_executes_brief_flag(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="pending_registration",
        action_type="brief_flag",
        params={"message": "Unregistered projects detected"},
        reason="test",
    )
    state = make_state(tmp_path)
    orch.act([action], state, root)
    flags_path = Path(root) / "system" / "vera" / "brief_flags.json"
    data = json.loads(flags_path.read_text())
    assert any("Unregistered" in f for f in data["flags"])


def test_act_executes_trigger_script(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="secops_timeout_sweep",
        action_type="trigger_script",
        params={"script": "/bin/echo --timeout-check", "agent": "secops.lead"},
        reason="test trigger",
    )
    state = make_state(tmp_path)
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.Popen.return_value = type("P", (), {"pid": 123})()
        orch.act([action], state, root)
        mock_sub.Popen.assert_called_once()
        assert mock_sub.Popen.call_args[0][0] == ["/bin/echo", "--timeout-check"]


def test_act_trigger_script_resolves_relative_path(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="sales_lead_gen",
        action_type="trigger_script",
        params={"script": "workspace/sales/agents/prospector/invoke.sh", "agent": "sales.prospector"},
        reason="test relative",
    )
    state = make_state(tmp_path)
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.Popen.return_value = type("P", (), {"pid": 123})()
        orch.act([action], state, root)
        argv = mock_sub.Popen.call_args[0][0]
        assert argv == [str(Path(root) / "workspace/sales/agents/prospector/invoke.sh")]


def test_act_continues_after_action_failure(tmp_path):
    root = make_os_root(tmp_path)
    bad = orch.Action(
        id="bad", action_type="trigger_script",
        params={"script": "/nonexistent/nope.sh", "agent": "x"}, reason="fails",
    )
    good = orch.Action(
        id="pending_registration", action_type="brief_flag",
        params={"message": "still ran"}, reason="test",
    )
    state = make_state(tmp_path)
    orch.act([bad, good], state, root)  # must not raise
    flags = json.loads((Path(root) / "system" / "vera" / "brief_flags.json").read_text())
    assert any("still ran" in f for f in flags["flags"])


def _write_log(root, lines):
    p = Path(root) / "system" / "logs" / "ren.log"
    p.write_text("\n".join(lines) + "\n")
    return p


def _log_stale_trigger():
    return {"type": "log_stale", "path": "system/logs/ren.log",
            "max_age_minutes": 5, "pattern": "Heartbeat:|daemon started"}


def test_log_stale_fires_when_last_match_old(tmp_path):
    from datetime import datetime, timedelta
    root = make_os_root(tmp_path)
    old = (datetime.now() - timedelta(minutes=30)).strftime("[%Y-%m-%dT%H:%M:%S]")
    _write_log(root, [f"{old} [INFO] [ren] Heartbeat: ok"])
    fires, _ = orch.evaluate_trigger(_log_stale_trigger(), None, root)
    assert fires


def test_log_stale_quiet_when_recent_match(tmp_path):
    from datetime import datetime
    root = make_os_root(tmp_path)
    now = datetime.now().strftime("[%Y-%m-%dT%H:%M:%S]")
    _write_log(root, ["[2026-01-01T00:00:00] [INFO] [ren] daemon started",
                      f"{now} [INFO] [ren] Heartbeat: ok"])
    fires, _ = orch.evaluate_trigger(_log_stale_trigger(), None, root)
    assert not fires


def test_log_stale_fires_when_no_match_or_missing(tmp_path):
    root = make_os_root(tmp_path)
    _write_log(root, ["[2026-01-01T00:00:00] [ERROR] [ren] crash"])
    fires, _ = orch.evaluate_trigger(_log_stale_trigger(), None, root)
    assert fires
    # missing log file entirely → daemon never started → fire
    (Path(root) / "system" / "logs" / "ren.log").unlink()
    fires, _ = orch.evaluate_trigger(_log_stale_trigger(), None, root)
    assert fires


def test_trigger_script_passes_run_id_and_agent_id_in_env(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="test_rule", action_type="trigger_script",
        params={"script": "system/scripts/does_not_run.sh", "agent": "sales.analyst"},
        reason="test",
    )
    state = orch.SystemState(
        agents={}, vector_index_age_hours=None, pending_registration_nonempty=False,
        audit_last_run=None, current_time=0, vera_state={},
    )
    captured_env = {}

    class FakeProc:
        pid = 4242

    def fake_popen(argv, env=None, **kwargs):
        captured_env.update(env or {})
        return FakeProc()

    with patch("orchestrator.subprocess.Popen", side_effect=fake_popen):
        orch.act([action], state, root)

    assert "AOS_RUN_ID" in captured_env and len(captured_env["AOS_RUN_ID"]) > 0
    assert captured_env["AOS_AGENT_ID"] == "sales.analyst"


def test_trigger_script_mints_a_fresh_run_id_each_call(tmp_path):
    root = make_os_root(tmp_path)
    action = orch.Action(
        id="test_rule", action_type="trigger_script",
        params={"script": "system/scripts/does_not_run.sh", "agent": "sales.analyst"},
        reason="test",
    )
    state = orch.SystemState(
        agents={}, vector_index_age_hours=None, pending_registration_nonempty=False,
        audit_last_run=None, current_time=0, vera_state={},
    )
    seen_run_ids = []

    class FakeProc:
        pid = 1

    def fake_popen(argv, env=None, **kwargs):
        seen_run_ids.append(env["AOS_RUN_ID"])
        return FakeProc()

    with patch("orchestrator.subprocess.Popen", side_effect=fake_popen):
        orch.act([action], state, root)
        orch.act([action], state, root)

    assert len(seen_run_ids) == 2
    assert seen_run_ids[0] != seen_run_ids[1]


def _recurring_action(propose_after=2):
    return orch.Action(
        id="sales_scout_failed_alert", action_type="telegram_alert",
        params={"agent_id": "sales.analyst", "message": "scout stale"},
        reason="Scout repeated failure", throttle_minutes=0,
        propose_after_recurrences=propose_after,
    )


def test_act_does_not_propose_below_recurrence_threshold(tmp_path):
    root = make_os_root(tmp_path)
    state = make_state(tmp_path)  # triggers_issued empty -> this is occurrence 1 of 2
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.run.return_value = type("R", (), {"returncode": 0, "stderr": b""})()
        orch.act([_recurring_action(propose_after=2)], state, root)
        calls = [c for c in mock_sub.run.call_args_list if "propose" in c.args[0]]
        assert calls == []


def test_act_proposes_kanban_task_at_recurrence_threshold(tmp_path):
    root = make_os_root(tmp_path)
    state = make_state(tmp_path, vera_state={
        **orch.DEFAULT_VERA_STATE,
        "triggers_issued": [{"id": "sales_scout_failed_alert", "at": time.time(), "reason": "x"}],
    })
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.run.return_value = type("R", (), {"returncode": 0, "stderr": b""})()
        orch.act([_recurring_action(propose_after=2)], state, root)
        propose_calls = [c for c in mock_sub.run.call_args_list if "propose" in c.args[0]]
        assert len(propose_calls) == 1
        argv = propose_calls[0].args[0]
        assert "--from" in argv and "executive.orchestrator" in argv
        assert "--project" in argv and "sales" in argv
        assert state.vera_state["proposed"]["sales_scout_failed_alert"]


def test_act_propose_passes_os_root_env_to_subprocess(tmp_path):
    root = make_os_root(tmp_path)
    state = make_state(tmp_path, vera_state={
        **orch.DEFAULT_VERA_STATE,
        "triggers_issued": [{"id": "sales_scout_failed_alert", "at": time.time(), "reason": "x"}],
    })
    with patch("orchestrator.subprocess") as mock_sub, patch.dict(os.environ, {"OS_ROOT": "/some/other/root"}):
        mock_sub.run.return_value = type("R", (), {"returncode": 0, "stderr": b""})()
        orch.act([_recurring_action(propose_after=2)], state, root)
        propose_calls = [c for c in mock_sub.run.call_args_list if "propose" in c.args[0]]
        assert propose_calls[0].kwargs["env"]["OS_ROOT"] == root


def test_act_does_not_reprop_within_cooldown(tmp_path):
    root = make_os_root(tmp_path)
    state = make_state(tmp_path, vera_state={
        **orch.DEFAULT_VERA_STATE,
        "triggers_issued": [{"id": "sales_scout_failed_alert", "at": time.time(), "reason": "x"}],
        "proposed": {"sales_scout_failed_alert": time.time()},
    })
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.run.return_value = type("R", (), {"returncode": 0, "stderr": b""})()
        orch.act([_recurring_action(propose_after=2)], state, root)
        propose_calls = [c for c in mock_sub.run.call_args_list if "propose" in c.args[0]]
        assert propose_calls == []
