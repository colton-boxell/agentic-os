#!/usr/bin/env python3
"""Vera — Agentic OS Orchestrator. Stateless sense→decide→act loop."""

from __future__ import annotations
import json, os, sys, time, logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
LOG_TAG = "[vera]"
EDMONTON = ZoneInfo("America/Edmonton")

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)

DEFAULT_VERA_STATE = {
    "last_pass": None,
    "audit_last_processed": None,
    "last_synthesis": None,
    "last_health_report": None,
    "throttle": {},
    "triggers_issued": [],
}


@dataclass
class AgentState:
    agent_id: str
    last_run: Optional[float]
    last_outcome: str           # "success" | "failure" | "unknown"
    output_age_seconds: Optional[float]
    consecutive_failures: int


@dataclass
class SystemState:
    agents: dict
    vector_index_age_hours: Optional[float]
    pending_registration_nonempty: bool
    audit_last_run: Optional[float]
    current_time: float
    vera_state: dict


def load_vera_state(os_root: str) -> dict:
    path = Path(os_root) / "system" / "vera" / "state.json"
    if not path.exists():
        return dict(DEFAULT_VERA_STATE)
    try:
        data = json.loads(path.read_text())
        # fill any missing keys from defaults
        return {**DEFAULT_VERA_STATE, **data}
    except Exception:
        return dict(DEFAULT_VERA_STATE)


def save_vera_state(os_root: str, state: dict) -> None:
    path = Path(os_root) / "system" / "vera" / "state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    os.replace(tmp, path)


def _parse_consecutive_failures(log_path: Path) -> tuple[str, int]:
    """Return (last_outcome, consecutive_failure_count) from a log file."""
    if not log_path.exists():
        return "unknown", 0
    lines = [l.strip() for l in log_path.read_text().splitlines() if l.strip()]
    if not lines:
        return "unknown", 0

    # split into runs by "start" markers
    runs = []
    current: list[str] = []
    for line in lines:
        if "start ===" in line or "Starting " in line.lower():
            if current:
                runs.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        runs.append(current)

    if not runs:
        return "unknown", 0

    def run_failed(run_lines: list[str]) -> bool:
        return any("[ERROR]" in l or "ERROR:" in l for l in run_lines)

    last_outcome = "failure" if run_failed(runs[-1]) else "success"
    failures = 0
    for run in reversed(runs):
        if run_failed(run):
            failures += 1
        else:
            break
    return last_outcome, failures


def _agent_output_age(os_root: str, agent_id: str, manifest_agent: dict) -> Optional[float]:
    """Return age in seconds of agent's primary output file, or None."""
    domain = None
    for write_path in manifest_agent.get("data_writes", []):
        if not write_path.endswith("/"):
            domain = write_path
            break
    if not domain:
        return None
    full = Path(os_root) / domain
    if full.exists():
        return time.time() - full.stat().st_mtime
    return None


def sense(os_root: str) -> SystemState:
    """Build SystemState from file reads. No Hermes calls."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest_agents = manifest.get("agents", {})

    vera_state = load_vera_state(os_root)
    agents: dict[str, AgentState] = {}

    for agent_id, agent_cfg in manifest_agents.items():
        log_rel = agent_cfg.get("automation", {}).get("log", f"system/logs/{agent_id}.log")
        log_path = Path(os_root) / log_rel
        last_run_flag = Path(os_root) / f"data/{agent_cfg.get('project', agent_id)}/.last_run"

        last_run: Optional[float] = None
        if last_run_flag.exists():
            last_run = last_run_flag.stat().st_mtime

        last_outcome, consecutive_failures = _parse_consecutive_failures(log_path)
        output_age = _agent_output_age(os_root, agent_id, agent_cfg)

        agents[agent_id] = AgentState(
            agent_id=agent_id,
            last_run=last_run,
            last_outcome=last_outcome,
            output_age_seconds=output_age,
            consecutive_failures=consecutive_failures,
        )

    # vector index
    vector_path = Path(os_root) / "memory" / "vectors" / "index.db"
    vector_age_hours: Optional[float] = None
    if vector_path.exists():
        vector_age_hours = (time.time() - vector_path.stat().st_mtime) / 3600

    # pending registration
    pending_path = Path(os_root) / "system" / "pending_registration.json"
    pending_nonempty = False
    if pending_path.exists():
        try:
            data = json.loads(pending_path.read_text())
            pending_nonempty = bool(data.get("projects") or data.get("pending"))
        except Exception:
            pending_nonempty = False

    # audit flag
    audit_flag = Path(os_root) / "data" / "audit" / ".last_run"
    audit_last_run: Optional[float] = audit_flag.stat().st_mtime if audit_flag.exists() else None

    return SystemState(
        agents=agents,
        vector_index_age_hours=vector_age_hours,
        pending_registration_nonempty=pending_nonempty,
        audit_last_run=audit_last_run,
        current_time=time.time(),
        vera_state=vera_state,
    )
