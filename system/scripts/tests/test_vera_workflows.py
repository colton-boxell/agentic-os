import json, os, time, pytest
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
                "soul": "/opt/data/projects/trading/SOUL.md",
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
