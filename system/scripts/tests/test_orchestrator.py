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
            "career.priya": {
                "project": "career",
                "automation": {"log": "system/logs/career_market_search.log"}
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
        "throttle": {"career.priya": 1234567000.0},
        "triggers_issued": []
    }
    orch.save_vera_state(root, data)
    loaded = orch.load_vera_state(root)
    assert loaded["last_pass"] == 1234567890.0
    assert loaded["throttle"]["career.priya"] == 1234567000.0


def test_sense_returns_system_state(tmp_path):
    root = make_os_root(tmp_path)
    state = orch.sense(root)
    assert isinstance(state, orch.SystemState)
    assert "career.priya" in state.agents
    assert state.agents["career.priya"].last_outcome in ("success", "failure", "unknown")


def test_sense_detects_pending_registration(tmp_path):
    root = make_os_root(tmp_path)
    pending = {"projects": ["curiosity_physics"], "generated_at": "2026-06-24"}
    (Path(root) / "system" / "pending_registration.json").write_text(json.dumps(pending))
    state = orch.sense(root)
    assert state.pending_registration_nonempty is True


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
    log = Path(root) / "system" / "logs" / "career_market_search.log"
    log.write_text(
        "[2026-06-24 10:00:00] [INFO] === career_market_search start ===\n"
        "[2026-06-24 10:01:00] [ERROR] hermes returned empty response\n"
        "[2026-06-24 10:30:00] [INFO] === career_market_search start ===\n"
        "[2026-06-24 10:31:00] [ERROR] hermes returned empty response\n"
        "[2026-06-24 11:00:00] [INFO] === career_market_search start ===\n"
        "[2026-06-24 11:01:00] [ERROR] hermes returned empty response\n"
    )
    state = orch.sense(root)
    assert state.agents["career.priya"].consecutive_failures == 3
