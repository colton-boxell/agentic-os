import json, os, time, yaml, pytest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

import orchestrator as orch
import vera_workflows as wf


def make_os_root(tmp_path):
    root = tmp_path / "agentic-os-root"
    (root / "system" / "vera").mkdir(parents=True)
    (root / "system" / "logs").mkdir(parents=True)
    (root / "data" / "audit").mkdir(parents=True)
    (root / "data" / "vera").mkdir(parents=True)
    (root / "memory" / "vectors").mkdir(parents=True)
    manifest = {
        "agents": {
            "trading.counsel": {
                "project": "trading",
                "soul": "/opt/data/agentic-os-root/workspace/trading/SOUL.md",
            }
        }
    }
    (root / "system" / "manifest.json").write_text(json.dumps(manifest))
    return str(root)


def make_state(tmp_path):
    return orch.SystemState(
        agents={},
        vector_index_age_hours=1.0,
        pending_registration_nonempty=False,
        audit_last_run=time.time(),
        current_time=time.time(),
        vera_state=dict(orch.DEFAULT_VERA_STATE),
    )


def test_learnings_routing_writes_to_learnings_md(tmp_path):
    root = make_os_root(tmp_path)
    suggestions = (Path(root) / "data" / "audit" / "SUGGESTIONS.md")
    suggestions.write_text(
        "# Suggestions\n"
        "## trading/quant/strategy.py\n"
        "- Float arithmetic on equity lacks Decimal\n"
    )
    # fake project learnings path
    learnings_dir = tmp_path / "projects" / "trading"
    learnings_dir.mkdir(parents=True)
    learnings_file = learnings_dir / "LEARNINGS.md"
    learnings_file.write_text("# Learnings\n")

    hermes_response = json.dumps({
        "trading.counsel": [
            "Float arithmetic on equity calculations lacks Decimal — trading/quant/strategy.py"
        ]
    })

    with patch("vera_workflows.call_hermes", return_value=hermes_response), \
         patch("vera_workflows.MANIFEST_AGENT_LEARNINGS",
               {"trading.counsel": str(learnings_file)}):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        result = wf.learnings_routing(make_state(tmp_path), vera_state, root, {})

    content = learnings_file.read_text()
    assert "[Vera —" in content
    assert "Source: code_audit.cass" in content
    assert "Decimal" in content
    assert vera_state["audit_last_processed"] is not None


def test_learnings_routing_updates_state_timestamp(tmp_path):
    root = make_os_root(tmp_path)
    (Path(root) / "data" / "audit" / "SUGGESTIONS.md").write_text("# empty")
    vera_state = dict(orch.DEFAULT_VERA_STATE)
    with patch("vera_workflows.call_hermes", return_value="{}"), \
         patch("vera_workflows.MANIFEST_AGENT_LEARNINGS", {}):
        wf.learnings_routing(make_state(tmp_path), vera_state, root, {})
    assert vera_state["audit_last_processed"] is not None


def test_failure_diagnosis_writes_to_memory(tmp_path):
    root = make_os_root(tmp_path)

    # create a fake agent log with errors
    log_path = Path(root) / "system" / "logs" / "trading.log"
    log_path.write_text(
        "[2026-06-24 10:00:00] [INFO] === trading start ===\n"
        "[2026-06-24 10:01:00] [ERROR] cointegration scan failed: timeout\n"
    )

    # fake soul and project yaml
    project_dir = tmp_path / "projects" / "trading"
    project_dir.mkdir(parents=True)
    (project_dir / "SOUL.md").write_text("# Trading Counsel\nStatistical arb system.")
    (project_dir / "PROJECT.yaml").write_text("agent_id: trading.counsel\n")

    memory_file = tmp_path / "projects" / "orchestrator" / "MEMORY.md"
    memory_file.parent.mkdir(parents=True)
    memory_file.write_text("# Memory\n")

    hermes_response = json.dumps({
        "agent_id": "trading.counsel",
        "failure_mode": "timeout",
        "likely_cause": "cointegration scan exceeded time limit",
        "recommended_action": "increase timeout or reduce universe size",
    })

    with patch("vera_workflows.call_hermes", return_value=hermes_response), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows._get_agent_log_path",
               return_value=str(log_path)), \
         patch("vera_workflows._get_agent_project_dir",
               return_value=str(project_dir)):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        params = {"agent_id": "trading.counsel"}
        wf.failure_diagnosis(make_state(tmp_path), vera_state, root, params)

    content = memory_file.read_text()
    assert "Failure Diagnosis" in content
    assert "trading.counsel" in content
    assert vera_state["throttle"].get("trading.counsel") is not None


def test_failure_diagnosis_handles_hermes_failure(tmp_path):
    root = make_os_root(tmp_path)
    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n")
    with patch("vera_workflows.call_hermes", side_effect=RuntimeError("timeout")), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows._get_agent_log_path", return_value="/nonexistent"), \
         patch("vera_workflows._get_agent_project_dir", return_value="/nonexistent"):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        result = wf.failure_diagnosis(make_state(tmp_path), vera_state, root,
                                      {"agent_id": "trading.counsel"})
    assert "failed" in result.lower() or "error" in result.lower()


def test_cross_agent_synthesis_writes_report(tmp_path):
    root = make_os_root(tmp_path)
    vera_data_dir = Path(root) / "data" / "vera"
    vera_data_dir.mkdir(parents=True, exist_ok=True)

    # fake agent memories
    trading_memory = tmp_path / "projects" / "trading" / "MEMORY.md"
    trading_memory.parent.mkdir(parents=True)
    trading_memory.write_text("# Memory\nDrawdown week 1, 2, 3 all low-signal.\n")

    sales_memory = tmp_path / "projects" / "sales" / "scout" / "MEMORY.md"
    sales_memory.parent.mkdir(parents=True)
    sales_memory.write_text("# Memory\nProspect signals thin in weeks 1, 2, 3.\n")

    hermes_response = json.dumps([
        {
            "finding": "Drawdown weeks align with thin prospect-signal weeks",
            "agents_implicated": ["trading.counsel", "sales.analyst"],
            "recommended_action": "Scout to note market-week correlation"
        }
    ])

    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n")

    agent_memories = {
        "trading.counsel": str(trading_memory),
        "sales.analyst": str(sales_memory),
    }

    with patch("vera_workflows.call_hermes", return_value=hermes_response), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows._get_all_agent_memories", return_value=agent_memories):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        wf.cross_agent_synthesis(make_state(tmp_path), vera_state, root, {})

    reports = list(vera_data_dir.glob("synthesis_*.md"))
    assert len(reports) == 1
    content = reports[0].read_text()
    assert "Cross-Agent Synthesis" in content
    assert "Drawdown" in content
    assert vera_state["last_synthesis"] is not None


def test_load_goal_returns_content_when_file_exists(tmp_path):
    goal_file = tmp_path / "GOAL.md"
    goal_file.write_text("# GOAL\nI want a penthouse and a sailboat.\n")
    with patch("vera_workflows.OS_ROOT", str(tmp_path)):
        result = wf._load_goal()
    assert "penthouse" in result
    assert "sailboat" in result


def test_load_goal_returns_empty_string_when_missing(tmp_path):
    with patch("vera_workflows.OS_ROOT", str(tmp_path)):
        result = wf._load_goal()
    assert result == ""


def test_cross_agent_synthesis_includes_goal_in_prompt(tmp_path):
    root = make_os_root(tmp_path)
    vera_data_dir = Path(root) / "data" / "vera"
    vera_data_dir.mkdir(parents=True, exist_ok=True)

    goal_file = Path(root) / "GOAL.md"
    goal_file.write_text("# GOAL\nThe OS exists to fund a penthouse in Edmonton.\n")

    trading_memory = tmp_path / "projects" / "trading" / "MEMORY.md"
    trading_memory.parent.mkdir(parents=True)
    trading_memory.write_text("# Memory\nNo trades yet.\n")

    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n")

    captured_prompts = []

    def fake_hermes(prompt):
        captured_prompts.append(prompt)
        return json.dumps([{
            "finding": "test",
            "agents_implicated": ["trading.quant"],
            "recommended_action": "none"
        }])

    with patch("vera_workflows.call_hermes", side_effect=fake_hermes), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows.OS_ROOT", str(root)), \
         patch("vera_workflows._get_all_agent_memories", return_value={"trading.quant": str(trading_memory)}):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        wf.cross_agent_synthesis(make_state(tmp_path), vera_state, root, {})

    assert len(captured_prompts) == 1
    assert "penthouse" in captured_prompts[0]


def test_agent_health_report_writes_report(tmp_path):
    root = make_os_root(tmp_path)
    vera_data_dir = Path(root) / "data" / "vera"
    vera_data_dir.mkdir(parents=True, exist_ok=True)

    learnings_file = tmp_path / "projects" / "trading" / "LEARNINGS.md"
    learnings_file.parent.mkdir(parents=True)
    learnings_file.write_text("# Learnings\n- Float arithmetic issue noted.\n")

    synthesis = vera_data_dir / f"synthesis_2026-06-10.md"
    synthesis.write_text("# Synthesis\nDrawdown correlates with thin postings.\n")

    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n- Triggered Priya 3 times this week.\n")

    hermes_response = (
        "## System Status: Healthy\n\n"
        "## Agent Assessments\n- trading.counsel: healthy\n\n"
        "## Systemic Patterns\n- No critical patterns.\n\n"
        "## Recommendations (Next 30 Days)\n- Monitor float arithmetic fix.\n"
    )

    agent_learnings = {"trading.counsel": str(learnings_file)}

    with patch("vera_workflows.call_hermes", return_value=hermes_response), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows._get_all_agent_learnings", return_value=agent_learnings):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        wf.agent_health_report(make_state(tmp_path), vera_state, root, {})

    report = vera_data_dir / "health_report.md"
    assert report.exists()
    content = report.read_text()
    assert "Health Report" in content
    assert "System Status" in content
    assert vera_state["last_health_report"] is not None


def test_invoke_agent_resolves_relative_script_against_os_root(tmp_path, monkeypatch):
    script = tmp_path / "workspace" / "sales" / "agents" / "scout" / "invoke.sh"
    script.parent.mkdir(parents=True)
    script.write_text("#!/bin/sh\nexit 0\n")
    script.chmod(0o755)
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"invoke": {"script": "workspace/sales/agents/scout/invoke.sh"}}
    msg = {"id": "m1", "from": "sales.lead", "subject": "test"}
    assert wf._invoke_agent("sales.analyst", entry, msg) is True


def test_invoke_agent_missing_script_skips_without_raising(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"invoke": {"script": "workspace/nope/invoke.sh"}}
    msg = {"id": "m2", "from": "sales.lead", "subject": "test"}
    assert wf._invoke_agent("sales.ghost", entry, msg) is False


def test_invoke_agent_falls_back_to_automation_script(tmp_path, monkeypatch):
    script = tmp_path / "workspace" / "contracting" / "agents" / "scanner" / "invoke.sh"
    script.parent.mkdir(parents=True)
    script.write_text("#!/bin/sh\nexit 0\n")
    script.chmod(0o755)
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"automation": {"script": "workspace/contracting/agents/scanner/invoke.sh"}}
    msg = {"id": "m3", "from": "sales.lead", "subject": "test", "type": "request"}
    assert wf._invoke_agent("contracting.scanner", entry, msg) is True


def test_invoke_agent_sweeps_old_memo_to_automation_only_entry(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"automation": {"script": "workspace/contracting/agents/scanner/invoke.sh"}}
    old_ts = (wf.datetime.now(wf.EDMONTON) - timedelta(hours=2)).isoformat()
    msg = {"id": "m4", "from": "devops.network_coordinator", "subject": "Re: demand signals",
           "type": "memo", "ts": old_ts}
    assert wf._invoke_agent("contracting.scanner", entry, msg) is True


def test_invoke_agent_leaves_fresh_memo_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"automation": {"script": "workspace/contracting/agents/scanner/invoke.sh"}}
    msg = {"id": "m5", "from": "devops.network_coordinator", "subject": "Re: demand signals",
           "type": "memo", "ts": wf.datetime.now(wf.EDMONTON).isoformat()}
    assert wf._invoke_agent("contracting.scanner", entry, msg) is False


def test_invoke_agent_sweeps_memo_with_naive_ts_instead_of_raising(tmp_path, monkeypatch):
    monkeypatch.setattr(wf, "OS_ROOT", str(tmp_path))
    entry = {"automation": {"script": "workspace/contracting/agents/scanner/invoke.sh"}}
    msg = {"id": "m6", "from": "devops.network_coordinator", "subject": "Re: demand signals",
           "type": "memo", "ts": wf.datetime.now().isoformat()}  # no tzinfo
    assert wf._invoke_agent("contracting.scanner", entry, msg) is True


def test_learnings_routing_parse_failure_does_not_stamp_state(tmp_path):
    """A hermes/parse failure must leave audit_last_processed untouched so the
    flag_newer_than_state trigger retries on the next pass (findings not dropped)."""
    root = make_os_root(tmp_path)
    (Path(root) / "data" / "audit" / "SUGGESTIONS.md").write_text(
        "## somefile.py\n- unroutable finding\n"
    )
    vera_state = dict(orch.DEFAULT_VERA_STATE)
    with patch("vera_workflows.call_hermes", return_value="not json at all"), \
         patch("vera_workflows.MANIFEST_AGENT_LEARNINGS", {}):
        try:
            wf.learnings_routing(make_state(tmp_path), vera_state, root, {})
        except Exception:
            pass
    assert vera_state["audit_last_processed"] is None
