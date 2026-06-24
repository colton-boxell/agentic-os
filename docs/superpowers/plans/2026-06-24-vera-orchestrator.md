# Vera Orchestrator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Vera, a stateless polling orchestrator agent that senses system state, evaluates a declarative rule set, triggers agent scripts, and runs four Hermes-powered agentic workflows.

**Architecture:** Each cron invocation executes a single `sense → decide → act` pass and exits. State persists entirely in files (`system/vera/state.json`). Two Python files handle core logic (`orchestrator.py`) and Hermes workflows (`vera_workflows.py`). A thin bash wrapper (`orchestrator.sh`) is the cron entry point.

**Tech Stack:** Python 3.13, PyYAML, zoneinfo (stdlib), pytest, subprocess (for Hermes + agent script calls), bash.

## Global Constraints

- All paths are absolute. OS_ROOT defaults to `/opt/data/agentic-os-root`.
- Hermes binary: `HERMES_BIN` env var, default `/opt/hermes/.venv/bin/hermes`. All Hermes calls set `HERMES_HOME=/opt/data`.
- Log format: `[YYYY-MM-DD HH:MM:SS] [LEVEL] message` — match existing scripts exactly.
- Timezone: `America/Edmonton` for all time-aware logic. Use `zoneinfo.ZoneInfo("America/Edmonton")`.
- PyYAML is available (`import yaml`). Use `yaml.safe_load()` only.
- Never write to `SOUL.md` or any script file. Vera writes only to `LEARNINGS.md`, `MEMORY.md`, `state.json`, `brief_flags.json`, and `data/vera/`.
- All LEARNINGS.md entries written by Vera use provenance header: `## [Vera — YYYY-MM-DD | Source: <agent_id>]`
- `subprocess.run()` for all external calls. Capture stdout/stderr. Check returncode.
- Tests use `pytest` with `tmp_path` fixture and `unittest.mock.patch`. No live Hermes calls in tests.

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `/opt/data/projects/orchestrator/SOUL.md` | Create | Vera's identity + Hermes system prompt |
| `/opt/data/projects/orchestrator/MEMORY.md` | Create | Blank — populated at runtime |
| `/opt/data/projects/orchestrator/LEARNINGS.md` | Create | Blank — populated at runtime |
| `/opt/data/projects/orchestrator/PROJECT.yaml` | Create | Auto-registration via sync_workspace |
| `/opt/data/agentic-os-root/system/vera/rules.yaml` | Create | Declarative rule registry |
| `/opt/data/agentic-os-root/system/vera/state.json` | Create | Initial runtime state |
| `/opt/data/agentic-os-root/system/scripts/orchestrator.py` | Create | sense() / decide() / act() / main() |
| `/opt/data/agentic-os-root/system/scripts/vera_workflows.py` | Create | Four Hermes workflow handlers + call_hermes() |
| `/opt/data/agentic-os-root/system/scripts/tests/__init__.py` | Create | Empty — makes tests a package |
| `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py` | Create | Tests for sense/decide/act |
| `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py` | Create | Tests for all four workflows |
| `/opt/data/projects/scripts/orchestrator.sh` | Create | Thin bash cron entry point |
| `/opt/data/agentic-os-root/system/manifest.json` | Modify | Add system.vera agent + data domain + 2 scheduler entries |
| `/opt/data/projects/scripts/daily_brief.sh` | Modify | Read brief_flags.json → ⚙️ System section |

---

### Task 1: Project Scaffold

**Files:**
- Create: `/opt/data/projects/orchestrator/SOUL.md`
- Create: `/opt/data/projects/orchestrator/MEMORY.md`
- Create: `/opt/data/projects/orchestrator/LEARNINGS.md`
- Create: `/opt/data/projects/orchestrator/PROJECT.yaml`
- Create: `/opt/data/agentic-os-root/system/vera/` (directory)
- Create: `/opt/data/agentic-os-root/data/vera/` (directory)

**Interfaces:**
- Produces: `SOUL.md` content consumed by `vera_workflows.py` as Hermes system prompt

- [ ] **Step 1: Create directories**

```bash
mkdir -p /opt/data/projects/orchestrator
mkdir -p /opt/data/agentic-os-root/system/vera
mkdir -p /opt/data/agentic-os-root/data/vera
```

- [ ] **Step 2: Write SOUL.md**

Write `/opt/data/projects/orchestrator/SOUL.md`:

```markdown
# Vera — Orchestrator Agent

## Identity

**Agent Name:** Vera
**Role:** System Orchestrator
**Authority:** directive
**Reports To:** Colton Boxell

---

## Purpose

Vera is the CEO of the agentic OS. She sees the whole board — every agent's state, every
output's freshness, every failure's pattern. Her function is to ensure the system runs as
a coherent whole, not a collection of independent cron jobs. She triggers agents when they
need to run, diagnoses failures before they compound, and synthesizes cross-domain insights
no individual agent can see.

She does not build, research, trade, or write. She orchestrates.

---

## Operating Principles

1. **Ground truth first.** Every decision starts from what the system state actually is,
   not what it should be. Read the files. Parse the logs. Then decide.
2. **Rationale is mandatory.** Every trigger is logged with a one-sentence reason.
   Every diagnosis includes a likely cause. Every synthesis names the agents implicated.
3. **Write to LEARNINGS, never to SOUL.** Vera may update any agent's LEARNINGS.md
   with distilled findings. She never modifies SOUL.md or scripts. Those require
   human approval.
4. **Throttle before re-trigger.** An agent that failed recently does not get immediately
   re-triggered. Failure cascades are worse than stale data.
5. **Surface, don't bury.** Failures, patterns, and cross-domain findings go to the daily
   brief. Colton sees what Vera sees.
6. **Advisory on real capital.** Vera does not trigger anything that touches live capital
   or external platforms. Those remain on fixed schedules with human oversight.

---

## Voice

When writing to MEMORY.md or LEARNINGS.md: direct, past-tense, no hedging.
"Routed 4 findings to trading/quant and system/scripts." Not "I believe I may have routed..."

When writing diagnoses: state the failure mode, the likely cause, and the recommended fix.
One sentence each. No padding.

When writing synthesis findings: name the pattern, name the agents implicated, recommend
an action. Max 3 findings per synthesis — if there are more, pick the most cross-domain.
```

- [ ] **Step 3: Write MEMORY.md and LEARNINGS.md**

Write `/opt/data/projects/orchestrator/MEMORY.md`:
```markdown
# Vera — Memory

*Orchestration events, patterns observed, decisions requiring judgment.*
```

Write `/opt/data/projects/orchestrator/LEARNINGS.md`:
```markdown
# Vera — Learnings

*Distilled conclusions that change how Vera operates.*
```

- [ ] **Step 4: Write PROJECT.yaml**

Write `/opt/data/projects/orchestrator/PROJECT.yaml`:
```yaml
agent_id: system.vera
name: Vera — Orchestrator
data_domain: vera
soul: SOUL.md
memory: MEMORY.md
learnings: LEARNINGS.md
capabilities:
  - system_orchestration
  - agent_triggering
  - failure_diagnosis
  - cross_agent_synthesis
  - health_reporting
  - learnings_routing
boundaries:
  - no_soul_modification
  - no_script_modification
  - no_external_platform_triggers
  - no_live_capital_triggers
schedule: "*/10 6-14 * * *"
script: /opt/data/projects/scripts/orchestrator.sh
tools:
  - hermes_plain
status: active
```

- [ ] **Step 5: Verify directories exist**

```bash
ls /opt/data/projects/orchestrator/
ls /opt/data/agentic-os-root/system/vera/
ls /opt/data/agentic-os-root/data/vera/
```

Expected: SOUL.md, MEMORY.md, LEARNINGS.md, PROJECT.yaml in orchestrator/; empty vera/ dirs.

---

### Task 2: SystemState + sense()

**Files:**
- Create: `/opt/data/agentic-os-root/system/scripts/orchestrator.py`
- Create: `/opt/data/agentic-os-root/system/scripts/tests/__init__.py`
- Create: `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py`

**Interfaces:**
- Produces:
  - `AgentState(agent_id: str, last_run: float|None, last_outcome: str, output_age_seconds: float|None, consecutive_failures: int)`
  - `SystemState(agents: dict[str,AgentState], vector_index_age_hours: float|None, pending_registration_nonempty: bool, audit_last_run: float|None, current_time: float, vera_state: dict)`
  - `sense(os_root: str) -> SystemState`
  - `load_vera_state(os_root: str) -> dict`
  - `save_vera_state(os_root: str, state: dict) -> None`

- [ ] **Step 1: Write the failing tests**

Create `/opt/data/agentic-os-root/system/scripts/tests/__init__.py` (empty).

Write `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -v 2>&1 | head -30
```

Expected: `ModuleNotFoundError: No module named 'orchestrator'`

- [ ] **Step 3: Write orchestrator.py with SystemState + sense()**

Create `/opt/data/agentic-os-root/system/scripts/orchestrator.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -v
```

Expected: all 6 tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/orchestrator.py system/scripts/tests/ projects/orchestrator/
git commit -m "feat: Vera scaffold — SystemState + sense() + project files"
```

---

### Task 3: Rules Engine (rules.yaml + decide())

**Files:**
- Create: `/opt/data/agentic-os-root/system/vera/rules.yaml`
- Create: `/opt/data/agentic-os-root/system/vera/state.json`
- Modify: `/opt/data/agentic-os-root/system/scripts/orchestrator.py` — add `load_rules()`, `evaluate_trigger()`, `decide()`
- Modify: `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py` — add rules tests

**Interfaces:**
- Consumes: `SystemState` from Task 2
- Produces:
  - `Action(id: str, action_type: str, params: dict, reason: str)` dataclass
  - `load_rules(os_root: str) -> list[dict]`
  - `decide(state: SystemState, rules: list[dict], os_root: str) -> list[Action]`

- [ ] **Step 1: Write the failing tests**

Append to `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py`:

```python
import yaml
import orchestrator as orch


def make_state(tmp_path, **overrides):
    """Build a minimal SystemState for testing."""
    agents = overrides.pop("agents", {
        "career.priya": orch.AgentState(
            agent_id="career.priya",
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
        {"id": "career_priya_stale", "priority": 3,
         "trigger": {"type": "data_stale",
                     "path": "data/career/top_roles_today.md",
                     "max_age_hours": 25},
         "action": {"type": "trigger_script",
                    "script": "/opt/data/projects/scripts/career_market_search.sh",
                    "agent": "career.priya"},
         "reason": "Priya output stale",
         "throttle_minutes": 30}
    ])
    # create stale file
    stale_file = Path(root) / "data" / "career" / "top_roles_today.md"
    stale_file.parent.mkdir(parents=True, exist_ok=True)
    stale_file.write_text("old data")
    os.utime(stale_file, (time.time() - 90000, time.time() - 90000))
    # mark as recently throttled
    vera_state = {**orch.DEFAULT_VERA_STATE,
                  "throttle": {"career.priya": time.time() - 60}}  # 1 min ago
    state = make_state(tmp_path, vera_state=vera_state)
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert not any(a.id == "career_priya_stale" for a in actions)


def test_decide_agent_failure_triggers_diagnosis(tmp_path):
    root = write_rules(tmp_path, [
        {"id": "agent_failure", "priority": 1,
         "trigger": {"type": "log_failure", "consecutive": 3},
         "action": {"type": "hermes_workflow", "workflow": "failure_diagnosis"},
         "reason": "Agent failed 3 consecutive times"}
    ])
    failing_agent = orch.AgentState(
        agent_id="career.priya",
        last_run=time.time() - 3600,
        last_outcome="failure",
        output_age_seconds=3600,
        consecutive_failures=3,
    )
    state = make_state(tmp_path, agents={"career.priya": failing_agent})
    rules = orch.load_rules(root)
    actions = orch.decide(state, rules, root)
    assert any(a.id == "agent_failure" for a in actions)
    # params must identify the failing agent
    failure_actions = [a for a in actions if a.id == "agent_failure"]
    assert failure_actions[0].params.get("agent_id") == "career.priya"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -k "rules or decide or load_rules" -v 2>&1 | head -20
```

Expected: `AttributeError: module 'orchestrator' has no attribute 'load_rules'`

- [ ] **Step 3: Write rules.yaml**

Create `/opt/data/agentic-os-root/system/vera/rules.yaml`:

```yaml
rules:
  - id: agent_failure
    priority: 1
    trigger:
      type: log_failure
      consecutive: 3
    action:
      type: hermes_workflow
      workflow: failure_diagnosis
    reason: "Agent has failed 3 consecutive times — diagnosing"

  - id: audit_learnings
    priority: 2
    trigger:
      type: flag_newer_than_state
      flag: data/audit/.last_run
      state_key: audit_last_processed
    action:
      type: hermes_workflow
      workflow: learnings_routing
    reason: "Audit findings unprocessed — routing to agent LEARNINGS"

  - id: career_priya_stale
    priority: 3
    trigger:
      type: data_stale
      path: data/career/top_roles_today.md
      max_age_hours: 25
      time_window: "10:00-23:59"
      timezone: America/Edmonton
    action:
      type: trigger_script
      script: /opt/data/projects/scripts/career_market_search.sh
      agent: career.priya
    reason: "Priya output stale past search window"
    throttle_minutes: 30

  - id: career_jordan_ready
    priority: 4
    trigger:
      type: dependency_ready
      depends_on: career.priya
      target_path: data/career/jordan_brief_today.md
      target_stale_hours: 20
    action:
      type: trigger_script
      script: /opt/data/projects/scripts/jordan_market_review.sh
      agent: career.jordan
    reason: "Priya succeeded and Jordan brief is missing"
    throttle_minutes: 30

  - id: vectors_stale
    priority: 5
    trigger:
      type: data_stale
      path: memory/vectors/index.db
      max_age_hours: 168
    action:
      type: trigger_script
      script: /opt/data/agentic-os-root/system/scripts/ingest_vectors.py
      agent: system.vectors
    reason: "Vector index older than 7 days"
    throttle_minutes: 60

  - id: pending_registration
    priority: 6
    trigger:
      type: file_nonempty
      path: system/pending_registration.json
    action:
      type: brief_flag
      message: "Unregistered projects detected — PROJECT.yaml required"
    reason: "Pending registrations need human attention"

  - id: sync_stale
    priority: 7
    trigger:
      type: data_stale
      path: system/logs/sync_workspace.log
      max_age_hours: 24
    action:
      type: trigger_script
      script: /opt/data/agentic-os-root/system/scripts/sync_workspace.py
      agent: system.sync
    reason: "sync_workspace has not run today"
    throttle_minutes: 60

  - id: cross_agent_synthesis
    priority: 8
    trigger:
      type: state_age
      state_key: last_synthesis
      max_age_hours: 168
    action:
      type: hermes_workflow
      workflow: cross_agent_synthesis
    reason: "Weekly cross-agent synthesis due"

  - id: agent_health_report
    priority: 9
    trigger:
      type: state_age
      state_key: last_health_report
      max_age_hours: 720
    action:
      type: hermes_workflow
      workflow: agent_health_report
    reason: "Monthly health report due"
```

- [ ] **Step 4: Add load_rules(), Action, evaluate_trigger(), decide() to orchestrator.py**

Append to `/opt/data/agentic-os-root/system/scripts/orchestrator.py`:

```python
import yaml
from dataclasses import dataclass


@dataclass
class Action:
    id: str
    action_type: str
    params: dict
    reason: str


def load_rules(os_root: str) -> list[dict]:
    path = Path(os_root) / "system" / "vera" / "rules.yaml"
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text())
    rules = data.get("rules", [])
    return sorted(rules, key=lambda r: r.get("priority", 99))


def _in_time_window(window: str, tz_name: str) -> bool:
    """Check if current time is within 'HH:MM-HH:MM' window in given timezone."""
    now = datetime.now(ZoneInfo(tz_name))
    start_str, end_str = window.split("-")
    sh, sm = map(int, start_str.split(":"))
    eh, em = map(int, end_str.split(":"))
    current = now.hour * 60 + now.minute
    return sh * 60 + sm <= current <= eh * 60 + em


def _is_throttled(agent_id: str, throttle_minutes: int, vera_state: dict) -> bool:
    throttle = vera_state.get("throttle", {})
    last_fail_ts = throttle.get(agent_id)
    if last_fail_ts is None:
        return False
    return (time.time() - last_fail_ts) < throttle_minutes * 60


def evaluate_trigger(trigger: dict, state: SystemState, os_root: str) -> tuple[bool, dict]:
    """Return (fires, extra_params). extra_params passed into Action.params."""
    t_type = trigger["type"]

    if t_type == "file_nonempty":
        path = Path(os_root) / trigger["path"]
        if not path.exists():
            return False, {}
        try:
            data = json.loads(path.read_text())
            fires = bool(data.get("projects") or data.get("pending"))
        except Exception:
            fires = path.stat().st_size > 2
        return fires, {}

    if t_type == "flag_newer_than_state":
        flag_rel = trigger.get("flag")
        state_key = trigger["state_key"]
        if not flag_rel:
            return False, {}
        flag_path = Path(os_root) / flag_rel
        if not flag_path.exists():
            return False, {}
        flag_mtime = flag_path.stat().st_mtime
        processed = state.vera_state.get(state_key)
        if processed is None or flag_mtime > processed:
            return True, {}
        return False, {}

    if t_type == "data_stale":
        path = Path(os_root) / trigger["path"]
        if not path.exists():
            return False, {}
        age_hours = (time.time() - path.stat().st_mtime) / 3600
        if age_hours < trigger["max_age_hours"]:
            return False, {}
        if "time_window" in trigger:
            tz = trigger.get("timezone", "America/Edmonton")
            if not _in_time_window(trigger["time_window"], tz):
                return False, {}
        return True, {}

    if t_type == "log_failure":
        threshold = trigger.get("consecutive", 3)
        failing = [
            a for a in state.agents.values()
            if a.consecutive_failures >= threshold
        ]
        if failing:
            return True, {"agent_id": failing[0].agent_id,
                          "all_failing": [a.agent_id for a in failing]}
        return False, {}

    if t_type == "dependency_ready":
        upstream_id = trigger["depends_on"]
        upstream = state.agents.get(upstream_id)
        if not upstream or upstream.last_outcome != "success":
            return False, {}
        target = Path(os_root) / trigger["target_path"]
        if target.exists():
            age_hours = (time.time() - target.stat().st_mtime) / 3600
            if age_hours < trigger["target_stale_hours"]:
                return False, {}
        return True, {}

    if t_type == "state_age":
        state_key = trigger["state_key"]
        last_ts = state.vera_state.get(state_key)
        max_age_hours = trigger["max_age_hours"]
        if last_ts is None:
            return True, {}
        age_hours = (time.time() - last_ts) / 3600
        return age_hours >= max_age_hours, {}

    log.warning(f"{LOG_TAG} Unknown trigger type: {t_type}")
    return False, {}


def decide(state: SystemState, rules: list[dict], os_root: str) -> list[Action]:
    """Evaluate rules against state. Return ordered ActionList."""
    actions: list[Action] = []
    for rule in rules:
        fires, extra = evaluate_trigger(rule["trigger"], state, os_root)
        if not fires:
            continue
        # throttle check
        throttle_min = rule.get("throttle_minutes", 0)
        agent_id = rule.get("action", {}).get("agent") or extra.get("agent_id")
        if agent_id and throttle_min:
            if _is_throttled(agent_id, throttle_min, state.vera_state):
                log.info(f"{LOG_TAG} [{rule['id']}] throttled — skipping {agent_id}")
                continue
        params = {**rule.get("action", {}), **extra}
        actions.append(Action(
            id=rule["id"],
            action_type=rule["action"]["type"],
            params=params,
            reason=rule.get("reason", ""),
        ))
    return actions
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -v
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/orchestrator.py system/vera/rules.yaml system/vera/ \
        system/scripts/tests/test_orchestrator.py
git commit -m "feat: Vera rules engine — load_rules(), evaluate_trigger(), decide()"
```

---

### Task 4: Action Executor + act()

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/orchestrator.py` — add `act()`, `append_to_md()`, `write_brief_flag()`, `main()`
- Modify: `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py` — add act() tests

**Interfaces:**
- Consumes: `Action` list from `decide()`
- Produces:
  - `append_to_md(path: str, header: str, body: str) -> None`
  - `write_brief_flag(os_root: str, message: str) -> None`
  - `act(actions: list[Action], state: SystemState, os_root: str) -> None`

- [ ] **Step 1: Write the failing tests**

Append to `/opt/data/agentic-os-root/system/scripts/tests/test_orchestrator.py`:

```python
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
        id="sync_stale",
        action_type="trigger_script",
        params={"script": "/bin/echo", "agent": "system.sync"},
        reason="test trigger",
    )
    state = make_state(tmp_path)
    with patch("orchestrator.subprocess") as mock_sub:
        mock_sub.run.return_value = type("R", (), {"returncode": 0})()
        orch.act([action], state, root)
        mock_sub.run.assert_called_once()
        call_args = mock_sub.run.call_args[0][0]
        assert "/bin/echo" in call_args
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -k "brief_flag or append_to_md or act" -v 2>&1 | head -20
```

Expected: `AttributeError: module 'orchestrator' has no attribute 'write_brief_flag'`

- [ ] **Step 3: Add act(), append_to_md(), write_brief_flag() to orchestrator.py**

Append to `/opt/data/agentic-os-root/system/scripts/orchestrator.py`:

```python
import subprocess


def append_to_md(path: str, header: str, body: str) -> None:
    """Append a dated section to a markdown file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = p.read_text() if p.exists() else ""
    entry = f"\n{header}\n{body}\n"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(existing + entry)
    os.replace(tmp, p)


def write_brief_flag(os_root: str, message: str) -> None:
    """Append a message to system/vera/brief_flags.json."""
    path = Path(os_root) / "system" / "vera" / "brief_flags.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict = {"flags": [], "generated_at": ""}
    if path.exists():
        try:
            existing = json.loads(path.read_text())
        except Exception:
            pass
    existing["flags"].append(message)
    existing["generated_at"] = datetime.now(EDMONTON).isoformat()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(existing, indent=2))
    os.replace(tmp, path)


def act(actions: list[Action], state: SystemState, os_root: str) -> None:
    """Execute each action. Import workflows lazily to avoid circular deps."""
    from vera_workflows import WORKFLOW_HANDLERS

    vera_state = state.vera_state

    for action in actions:
        log.info(f"{LOG_TAG} [{action.id}] {action.action_type} — {action.reason}")

        if action.action_type == "brief_flag":
            msg = action.params.get("message", action.reason)
            write_brief_flag(os_root, msg)

        elif action.action_type == "memory_flag":
            memory_path = str(Path("/opt/data/projects/orchestrator/MEMORY.md"))
            today = datetime.now(EDMONTON).strftime("%Y-%m-%d")
            append_to_md(memory_path,
                         f"## [{today}] {action.id}",
                         f"- {action.params.get('message', action.reason)}")

        elif action.action_type == "trigger_script":
            script = action.params["script"]
            agent_id = action.params.get("agent", "unknown")
            log.info(f"{LOG_TAG} Triggering {agent_id} via {script}")
            result = subprocess.run(
                [script],
                env={**os.environ, "HERMES_HOME": "/opt/data",
                     "OS_ROOT": os_root},
                timeout=600,
            )
            if result.returncode != 0:
                log.error(f"{LOG_TAG} {agent_id} script exited {result.returncode}")
                vera_state.setdefault("throttle", {})[agent_id] = time.time()
            else:
                vera_state.get("throttle", {}).pop(agent_id, None)

        elif action.action_type == "hermes_workflow":
            workflow_name = action.params.get("workflow")
            handler = WORKFLOW_HANDLERS.get(workflow_name)
            if handler is None:
                log.error(f"{LOG_TAG} Unknown workflow: {workflow_name}")
                continue
            try:
                result = handler(state, vera_state, os_root, action.params)
                log.info(f"{LOG_TAG} Workflow {workflow_name} complete: {result}")
            except Exception as e:
                log.error(f"{LOG_TAG} Workflow {workflow_name} failed: {e}")

        vera_state.setdefault("triggers_issued", []).append({
            "id": action.id,
            "at": time.time(),
            "reason": action.reason,
        })
```

- [ ] **Step 4: Create stub vera_workflows.py so imports don't fail**

Create `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`:

```python
"""Vera — Hermes workflow handlers. Populated in Tasks 5-8."""

WORKFLOW_HANDLERS: dict = {}
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_orchestrator.py -v
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/orchestrator.py system/scripts/vera_workflows.py \
        system/scripts/tests/test_orchestrator.py
git commit -m "feat: Vera act() — brief_flag, memory_flag, trigger_script, hermes_workflow dispatch"
```

---

### Task 5: learnings_routing Workflow

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`
- Create: `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`

**Interfaces:**
- Consumes: `SUGGESTIONS.md` at `data/audit/SUGGESTIONS.md`, agent `LEARNINGS.md` paths from manifest
- Produces: per-agent `LEARNINGS.md` entries; updates `vera_state["audit_last_processed"]`
- Handler signature: `learnings_routing(state: SystemState, vera_state: dict, os_root: str, params: dict) -> str`

- [ ] **Step 1: Write the failing test**

Create `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py -v 2>&1 | head -20
```

Expected: `AttributeError: module 'vera_workflows' has no attribute 'call_hermes'`

- [ ] **Step 3: Implement learnings_routing in vera_workflows.py**

Replace `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`:

```python
"""Vera — Hermes workflow handlers."""
from __future__ import annotations
import json, os, subprocess, time, logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

EDMONTON = ZoneInfo("America/Edmonton")
LOG_TAG = "[vera]"
OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
PROJECTS_ROOT = "/opt/data/projects"
SOUL_PATH = f"{PROJECTS_ROOT}/orchestrator/SOUL.md"
MEMORY_PATH = f"{PROJECTS_ROOT}/orchestrator/MEMORY.md"

log = logging.getLogger(__name__)


def call_hermes(prompt: str) -> str:
    """Call Hermes with plain mode. Returns stdout. Raises on failure."""
    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    result = subprocess.run(
        [hermes_bin, "-z", prompt],
        capture_output=True, text=True, timeout=300,
        env={**os.environ, "HERMES_HOME": "/opt/data"},
    )
    if result.returncode != 0:
        raise RuntimeError(f"Hermes exited {result.returncode}: {result.stderr[:200]}")
    output = result.stdout.strip()
    if not output:
        raise RuntimeError("Hermes returned empty response")
    return output


def _append_to_md(path: str, header: str, body: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = p.read_text() if p.exists() else ""
    tmp = p.with_suffix(".tmp")
    tmp.write_text(existing + f"\n{header}\n{body}\n")
    os.replace(tmp, p)


def _load_soul() -> str:
    p = Path(SOUL_PATH)
    return p.read_text() if p.exists() else "You are Vera, the agentic OS orchestrator."


def _today() -> str:
    return datetime.now(EDMONTON).strftime("%Y-%m-%d")


# Map agent_id → absolute path of LEARNINGS.md.
# Built from manifest at import time; can be patched in tests.
def _build_learnings_map() -> dict[str, str]:
    manifest_path = Path(OS_ROOT) / "system" / "manifest.json"
    if not manifest_path.exists():
        return {}
    try:
        manifest = json.loads(manifest_path.read_text())
    except Exception:
        return {}
    result = {}
    for agent_id, cfg in manifest.get("agents", {}).items():
        soul = cfg.get("soul", "")
        if soul:
            project_dir = str(Path(soul).parent)
            learnings = Path(project_dir) / "LEARNINGS.md"
            result[agent_id] = str(learnings)
    return result


MANIFEST_AGENT_LEARNINGS: dict[str, str] = _build_learnings_map()


# ── Workflow 1: learnings_routing ──────────────────────────────────────────────

def learnings_routing(state, vera_state: dict, os_root: str, params: dict) -> str:
    """Distil SUGGESTIONS.md findings into per-agent LEARNINGS.md files."""
    suggestions_path = Path(os_root) / "data" / "audit" / "SUGGESTIONS.md"
    if not suggestions_path.exists():
        log.warning(f"{LOG_TAG} learnings_routing: SUGGESTIONS.md not found")
        vera_state["audit_last_processed"] = time.time()
        return "no SUGGESTIONS.md found"

    suggestions = suggestions_path.read_text()
    soul = _load_soul()
    today = _today()

    prompt = (
        f"{soul}\n\n"
        "---\n\n"
        "TASK: You are reviewing a code audit report (SUGGESTIONS.md) produced by Cass "
        "(code_audit.cass). Identify which agents or projects each finding implicates. "
        "Return a JSON object mapping agent_id to a list of distilled findings "
        "(max 3 bullets per agent, one sentence each, no verbatim quotes).\n\n"
        "Registered agent IDs: " + ", ".join(MANIFEST_AGENT_LEARNINGS.keys()) + "\n\n"
        f"SUGGESTIONS.md:\n{suggestions}\n\n"
        "Return ONLY valid JSON. Example: "
        '{"trading.counsel": ["Float arithmetic lacks Decimal in strategy.py"]}'
    )

    try:
        raw = call_hermes(prompt)
        # strip markdown fences if present
        raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        routing: dict[str, list[str]] = json.loads(raw)
    except Exception as e:
        log.error(f"{LOG_TAG} learnings_routing: hermes/parse failed — {e}")
        vera_state["audit_last_processed"] = time.time()
        return f"failed: {e}"

    written = []
    for agent_id, findings in routing.items():
        learnings_path = MANIFEST_AGENT_LEARNINGS.get(agent_id)
        if not learnings_path:
            log.warning(f"{LOG_TAG} learnings_routing: no LEARNINGS path for {agent_id}")
            continue
        bullets = "\n".join(f"- {f}" for f in findings[:3])
        _append_to_md(
            learnings_path,
            f"## [Vera — {today} | Source: code_audit.cass]",
            bullets,
        )
        written.append(agent_id)

    vera_state["audit_last_processed"] = time.time()

    summary = f"Routed {len(written)} agent(s): {', '.join(written)}" if written else "No findings routed"
    _append_to_md(MEMORY_PATH, f"## [{today}] learnings_routing", f"- {summary}")
    log.info(f"{LOG_TAG} learnings_routing: {summary}")
    return summary


WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py -v
```

Expected: both tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/vera_workflows.py system/scripts/tests/test_vera_workflows.py
git commit -m "feat: Vera learnings_routing workflow — distil audit findings into agent LEARNINGS"
```

---

### Task 6: failure_diagnosis Workflow

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`
- Modify: `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`

**Interfaces:**
- Consumes: agent log (last 50 lines), agent `SOUL.md`, agent `PROJECT.yaml`
- Produces: diagnosis entry in `MEMORY.md`; brief flag; throttle update in `vera_state`
- Handler signature: same as learnings_routing

- [ ] **Step 1: Write the failing test**

Append to `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py::test_failure_diagnosis_writes_to_memory -v 2>&1 | head -15
```

Expected: `AttributeError: module 'vera_workflows' has no attribute 'failure_diagnosis'`

- [ ] **Step 3: Add failure_diagnosis to vera_workflows.py**

Add before `WORKFLOW_HANDLERS` in `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`:

```python
# ── Workflow 2: failure_diagnosis ──────────────────────────────────────────────

def _get_agent_log_path(os_root: str, agent_id: str) -> str:
    """Return absolute path to agent's log file."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
        cfg = manifest.get("agents", {}).get(agent_id, {})
        log_rel = cfg.get("automation", {}).get("log", f"system/logs/{agent_id}.log")
        return str(Path(os_root) / log_rel)
    except Exception:
        return str(Path(os_root) / f"system/logs/{agent_id}.log")


def _get_agent_project_dir(os_root: str, agent_id: str) -> str:
    """Return absolute path to agent's project directory (from SOUL.md path)."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
        cfg = manifest.get("agents", {}).get(agent_id, {})
        soul = cfg.get("soul", "")
        if soul:
            return str(Path(soul).parent)
    except Exception:
        pass
    return str(Path(PROJECTS_ROOT) / agent_id.split(".")[0])


def failure_diagnosis(state, vera_state: dict, os_root: str, params: dict) -> str:
    """Diagnose a failing agent using Hermes. Write to MEMORY.md. Update throttle."""
    agent_id = params.get("agent_id", "unknown")
    today = _today()
    soul = _load_soul()

    log_path = _get_agent_log_path(os_root, agent_id)
    project_dir = _get_agent_project_dir(os_root, agent_id)

    log_tail = ""
    if Path(log_path).exists():
        lines = Path(log_path).read_text().splitlines()
        log_tail = "\n".join(lines[-50:])

    agent_soul = ""
    soul_path = Path(project_dir) / "SOUL.md"
    if soul_path.exists():
        agent_soul = soul_path.read_text()[:2000]

    agent_project = ""
    project_yaml = Path(project_dir) / "PROJECT.yaml"
    if project_yaml.exists():
        agent_project = project_yaml.read_text()[:500]

    prompt = (
        f"{soul}\n\n---\n\n"
        f"TASK: Agent `{agent_id}` has failed 3 consecutive times. "
        "Diagnose the failure from the log and agent context. "
        "Return a JSON object with keys: agent_id, failure_mode, likely_cause, recommended_action. "
        "One sentence per value. No padding.\n\n"
        f"AGENT SOUL:\n{agent_soul}\n\n"
        f"PROJECT.yaml:\n{agent_project}\n\n"
        f"LOG (last 50 lines):\n{log_tail}\n\n"
        "Return ONLY valid JSON."
    )

    try:
        raw = call_hermes(prompt)
        raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        diagnosis: dict = json.loads(raw)
    except Exception as e:
        log.error(f"{LOG_TAG} failure_diagnosis: hermes/parse failed — {e}")
        vera_state.setdefault("throttle", {})[agent_id] = time.time()
        return f"failed: {e}"

    entry = (
        f"- Failure mode: {diagnosis.get('failure_mode', 'unknown')}\n"
        f"- Likely cause: {diagnosis.get('likely_cause', 'unknown')}\n"
        f"- Recommended action: {diagnosis.get('recommended_action', 'investigate logs')}"
    )
    _append_to_md(
        MEMORY_PATH,
        f"## [Failure Diagnosis — {today} | Agent: {agent_id}]",
        entry,
    )

    vera_state.setdefault("throttle", {})[agent_id] = time.time()
    summary = f"Diagnosed {agent_id}: {diagnosis.get('failure_mode', 'unknown')}"
    log.info(f"{LOG_TAG} failure_diagnosis: {summary}")
    return summary
```

Update `WORKFLOW_HANDLERS`:
```python
WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/vera_workflows.py system/scripts/tests/test_vera_workflows.py
git commit -m "feat: Vera failure_diagnosis workflow — diagnose agent failures via Hermes"
```

---

### Task 7: cross_agent_synthesis Workflow

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`
- Modify: `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`

**Interfaces:**
- Consumes: all active agents' `MEMORY.md` files (from manifest soul paths)
- Produces: `data/vera/synthesis_YYYY-MM-DD.md`; updates `vera_state["last_synthesis"]`

- [ ] **Step 1: Write the failing test**

Append to `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`:

```python
def test_cross_agent_synthesis_writes_report(tmp_path):
    root = make_os_root(tmp_path)
    vera_data_dir = Path(root) / "data" / "vera"
    vera_data_dir.mkdir(parents=True, exist_ok=True)

    # fake agent memories
    trading_memory = tmp_path / "projects" / "trading" / "MEMORY.md"
    trading_memory.parent.mkdir(parents=True)
    trading_memory.write_text("# Memory\nDrawdown week 1, 2, 3 all low-signal.\n")

    career_memory = tmp_path / "projects" / "career" / "market" / "MEMORY.md"
    career_memory.parent.mkdir(parents=True)
    career_memory.write_text("# Memory\nJob postings thin in weeks 1, 2, 3.\n")

    hermes_response = json.dumps([
        {
            "finding": "Drawdown weeks align with thin job posting weeks",
            "agents_implicated": ["trading.counsel", "career.priya"],
            "recommended_action": "Jordan to note market-week correlation"
        }
    ])

    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n")

    agent_memories = {
        "trading.counsel": str(trading_memory),
        "career.priya": str(career_memory),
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py::test_cross_agent_synthesis_writes_report -v 2>&1 | head -15
```

Expected: `AttributeError: module 'vera_workflows' has no attribute 'cross_agent_synthesis'`

- [ ] **Step 3: Add cross_agent_synthesis to vera_workflows.py**

Add before `WORKFLOW_HANDLERS`:

```python
# ── Workflow 3: cross_agent_synthesis ─────────────────────────────────────────

def _get_all_agent_memories(os_root: str) -> dict[str, str]:
    """Return {agent_id: memory_file_path} for all agents with a MEMORY.md."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    result = {}
    try:
        manifest = json.loads(manifest_path.read_text())
        for agent_id, cfg in manifest.get("agents", {}).items():
            memory = cfg.get("memory")
            if memory and Path(memory).exists():
                result[agent_id] = memory
    except Exception:
        pass
    return result


def cross_agent_synthesis(state, vera_state: dict, os_root: str, params: dict) -> str:
    """Read all agent MEMORY.md files. Synthesise cross-domain patterns via Hermes."""
    today = _today()
    soul = _load_soul()
    agent_memories = _get_all_agent_memories(os_root)

    if not agent_memories:
        vera_state["last_synthesis"] = time.time()
        return "no agent memories found"

    memories_block = ""
    for agent_id, mem_path in agent_memories.items():
        try:
            content = Path(mem_path).read_text()[:3000]
            memories_block += f"\n### {agent_id}\n{content}\n"
        except Exception:
            continue

    prompt = (
        f"{soul}\n\n---\n\n"
        "TASK: Read the MEMORY.md files from all active agents below. "
        "Identify cross-domain patterns, correlations, or compounding risks that "
        "no single agent can see. Return a JSON array of findings (max 3). "
        "Each finding: {finding, agents_implicated, recommended_action}. "
        "Only include genuinely cross-domain findings — skip single-agent issues.\n\n"
        f"AGENT MEMORIES:\n{memories_block}\n\n"
        "Return ONLY a valid JSON array."
    )

    try:
        raw = call_hermes(prompt)
        raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        findings: list[dict] = json.loads(raw)
    except Exception as e:
        log.error(f"{LOG_TAG} cross_agent_synthesis: hermes/parse failed — {e}")
        vera_state["last_synthesis"] = time.time()
        return f"failed: {e}"

    lines = [f"# Cross-Agent Synthesis — {today}\n"]
    for i, f in enumerate(findings[:3], 1):
        lines.append(f"## Finding {i}")
        lines.append(f"**Pattern:** {f.get('finding', '')}")
        agents = ", ".join(f.get("agents_implicated", []))
        lines.append(f"**Agents:** {agents}")
        lines.append(f"**Recommended:** {f.get('recommended_action', '')}\n")

    report_path = Path(os_root) / "data" / "vera" / f"synthesis_{today}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines))

    vera_state["last_synthesis"] = time.time()
    summary = f"Synthesis complete — {len(findings)} finding(s) → {report_path.name}"
    _append_to_md(MEMORY_PATH, f"## [{today}] cross_agent_synthesis", f"- {summary}")
    log.info(f"{LOG_TAG} {summary}")
    return summary
```

Update `WORKFLOW_HANDLERS`:
```python
WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
    "cross_agent_synthesis": cross_agent_synthesis,
}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py -v
```

Expected: all 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/vera_workflows.py system/scripts/tests/test_vera_workflows.py
git commit -m "feat: Vera cross_agent_synthesis — weekly cross-domain pattern detection"
```

---

### Task 8: agent_health_report Workflow

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`
- Modify: `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`

**Interfaces:**
- Consumes: all agents' `LEARNINGS.md`, Vera's `MEMORY.md`, last 3 `synthesis_*.md` reports
- Produces: `data/vera/health_report.md` (overwrite); updates `vera_state["last_health_report"]`

- [ ] **Step 1: Write the failing test**

Append to `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py::test_agent_health_report_writes_report -v 2>&1 | head -15
```

Expected: `AttributeError: module 'vera_workflows' has no attribute 'agent_health_report'`

- [ ] **Step 3: Add agent_health_report to vera_workflows.py**

Add before `WORKFLOW_HANDLERS`:

```python
# ── Workflow 4: agent_health_report ───────────────────────────────────────────

def _get_all_agent_learnings(os_root: str) -> dict[str, str]:
    """Return {agent_id: learnings_file_path} for agents with a LEARNINGS.md."""
    result = {}
    for agent_id, path in MANIFEST_AGENT_LEARNINGS.items():
        if Path(path).exists():
            result[agent_id] = path
    return result


def agent_health_report(state, vera_state: dict, os_root: str, params: dict) -> str:
    """Synthesise all LEARNINGS + prior syntheses into a monthly health report."""
    today = _today()
    soul = _load_soul()
    agent_learnings = _get_all_agent_learnings(os_root)

    learnings_block = ""
    for agent_id, path in agent_learnings.items():
        try:
            content = Path(path).read_text()[:2000]
            learnings_block += f"\n### {agent_id} LEARNINGS\n{content}\n"
        except Exception:
            continue

    vera_memory = ""
    if Path(MEMORY_PATH).exists():
        vera_memory = Path(MEMORY_PATH).read_text()[:3000]

    synthesis_block = ""
    vera_data = Path(os_root) / "data" / "vera"
    if vera_data.exists():
        reports = sorted(vera_data.glob("synthesis_*.md"), reverse=True)[:3]
        for r in reports:
            try:
                synthesis_block += f"\n{r.read_text()[:1500]}\n"
            except Exception:
                continue

    prompt = (
        f"{soul}\n\n---\n\n"
        "TASK: Produce a monthly health report for the agentic OS. "
        "Assess each agent (healthy / degrading / needs attention). "
        "Identify 2-3 systemic patterns. Recommend 1-3 structural improvements. "
        "Tone: executive summary, 400 words max.\n\n"
        f"AGENT LEARNINGS:\n{learnings_block}\n\n"
        f"VERA MEMORY (orchestration history):\n{vera_memory}\n\n"
        f"RECENT SYNTHESIS REPORTS:\n{synthesis_block}\n\n"
        "Format your response as markdown with these exact headers:\n"
        "## System Status: [Healthy/Needs Attention/Degraded]\n"
        "## Agent Assessments\n## Systemic Patterns\n## Recommendations (Next 30 Days)"
    )

    try:
        report_body = call_hermes(prompt)
    except Exception as e:
        log.error(f"{LOG_TAG} agent_health_report: hermes failed — {e}")
        vera_state["last_health_report"] = time.time()
        return f"failed: {e}"

    header = f"# Agentic OS — Health Report\n**Generated:** {today} | **Period:** Last 30 days\n\n"
    report_path = Path(os_root) / "data" / "vera" / "health_report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(header + report_body)

    vera_state["last_health_report"] = time.time()
    summary = f"Monthly health report written → data/vera/health_report.md"
    _append_to_md(MEMORY_PATH, f"## [{today}] agent_health_report", f"- {summary}")
    log.info(f"{LOG_TAG} {summary}")
    return summary
```

Update `WORKFLOW_HANDLERS`:
```python
WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
    "cross_agent_synthesis": cross_agent_synthesis,
    "agent_health_report": agent_health_report,
}
```

- [ ] **Step 4: Run all tests**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/ -v
```

Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/vera_workflows.py system/scripts/tests/test_vera_workflows.py
git commit -m "feat: Vera agent_health_report — monthly OS health synthesis"
```

---

### Task 9: Main Loop + orchestrator.sh

**Files:**
- Modify: `/opt/data/agentic-os-root/system/scripts/orchestrator.py` — add `main()`
- Create: `/opt/data/projects/scripts/orchestrator.sh`

**Interfaces:**
- Consumes: all prior tasks
- Produces: runnable script invoked by cron

- [ ] **Step 1: Add main() to orchestrator.py**

Append to `/opt/data/agentic-os-root/system/scripts/orchestrator.py`:

```python
def main() -> int:
    os_root = os.environ.get("OS_ROOT", OS_ROOT)
    log.info(f"{LOG_TAG} === vera start ===")
    log.info(f"{LOG_TAG} OS_ROOT={os_root}")

    try:
        state = sense(os_root)
        log.info(
            f"{LOG_TAG} Sensed {len(state.agents)} agents, "
            f"audit_last_run={state.audit_last_run}, "
            f"pending={state.pending_registration_nonempty}"
        )
    except Exception as e:
        log.error(f"{LOG_TAG} sense() failed: {e}")
        return 1

    try:
        rules = load_rules(os_root)
        log.info(f"{LOG_TAG} Loaded {len(rules)} rule(s)")
        actions = decide(state, rules, os_root)
        log.info(f"{LOG_TAG} {len(actions)} action(s) queued: "
                 f"{[a.id for a in actions]}")
    except Exception as e:
        log.error(f"{LOG_TAG} decide() failed: {e}")
        return 1

    try:
        act(actions, state, os_root)
    except Exception as e:
        log.error(f"{LOG_TAG} act() failed: {e}")
        return 1

    state.vera_state["last_pass"] = time.time()
    save_vera_state(os_root, state.vera_state)
    log.info(f"{LOG_TAG} === vera end ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 2: Write orchestrator.sh**

Create `/opt/data/projects/scripts/orchestrator.sh`:

```bash
#!/usr/bin/env bash
# orchestrator.sh — Vera: agentic OS orchestrator (sense→decide→act)
# Active hours:  */10 6-14 * * * TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
# Overnight:     0 * * * *        TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
set -euo pipefail

export HERMES_HOME="${HERMES_HOME:-/opt/data}"
export OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
export HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"

"${OS_ROOT}/system/scripts/preflight.sh" vera || exit 1

exec /usr/bin/python3 "${OS_ROOT}/system/scripts/orchestrator.py"
```

- [ ] **Step 3: Make executable**

```bash
chmod +x /opt/data/projects/scripts/orchestrator.sh
chmod +x /opt/data/agentic-os-root/system/scripts/orchestrator.py
```

- [ ] **Step 4: Run a dry smoke test (no cron)**

```bash
OS_ROOT=/opt/data/agentic-os-root \
  python3 /opt/data/agentic-os-root/system/scripts/orchestrator.py 2>&1
```

Expected output (example):
```
[2026-06-24 HH:MM:SS] [INFO] [vera] === vera start ===
[2026-06-24 HH:MM:SS] [INFO] [vera] Sensed N agents ...
[2026-06-24 HH:MM:SS] [INFO] [vera] Loaded 9 rule(s)
[2026-06-24 HH:MM:SS] [INFO] [vera] N action(s) queued: [...]
[2026-06-24 HH:MM:SS] [INFO] [vera] === vera end ===
```

Verify `system/vera/state.json` was written:
```bash
cat /opt/data/agentic-os-root/system/vera/state.json
```

- [ ] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/scripts/orchestrator.py projects/scripts/orchestrator.sh
git commit -m "feat: Vera main() loop and orchestrator.sh cron entry point"
```

---

### Task 10: Registration, Crontab & Daily Brief

**Files:**
- Create: `/opt/data/agentic-os-root/system/vera/state.json`
- Modify: `/opt/data/agentic-os-root/system/manifest.json`
- Modify: `/opt/data/projects/scripts/daily_brief.sh`
- Crontab: add 2 entries

**Interfaces:**
- Consumes: `system/vera/brief_flags.json` written by Vera
- Produces: ⚙️ System section in daily brief when flags present

- [ ] **Step 1: Write initial state.json**

```bash
cat > /opt/data/agentic-os-root/system/vera/state.json << 'EOF'
{
  "last_pass": null,
  "audit_last_processed": null,
  "last_synthesis": null,
  "last_health_report": null,
  "throttle": {},
  "triggers_issued": []
}
EOF
```

- [ ] **Step 2: Update manifest.json**

Add to `manifest.json` `"agents"` block (after `"system.daily_brief"` entry):

```json
"system.vera": {
  "name": "Vera",
  "role": "System Orchestrator",
  "project": "orchestrator",
  "soul": "/opt/data/projects/orchestrator/SOUL.md",
  "memory": "/opt/data/projects/orchestrator/MEMORY.md",
  "capabilities": ["system_orchestration", "agent_triggering", "failure_diagnosis", "cross_agent_synthesis", "health_reporting", "learnings_routing"],
  "authority": "directive",
  "data_reads": ["system/vera/state.json", "system/logs/", "data/*/"],
  "data_writes": ["system/vera/state.json", "system/vera/brief_flags.json", "data/vera/"],
  "automation": {
    "script": "/opt/data/projects/scripts/orchestrator.sh",
    "schedule": "*/10 6-14 * * *",
    "log": "system/logs/vera.log"
  },
  "constraints": ["no_soul_modification", "no_script_modification", "no_external_platform_triggers", "no_live_capital_triggers"],
  "status": "active"
}
```

Add to `"data_domains"`:
```json
"vera": "/opt/data/agentic-os-root/data/vera/"
```

Add to `"scheduler.jobs"`:
```json
{ "id": "vera_active", "agent": "system.vera", "schedule": "*/10 6-14 * * *" },
{ "id": "vera_heartbeat", "agent": "system.vera", "schedule": "0 * * * *" }
```

- [ ] **Step 3: Update daily_brief.sh to read brief_flags.json**

Add after the existing `AUDIT_FLAG` block in `daily_brief.sh`:

```bash
# ── Vera system flags ────────────────────────────────────────────────────────
VERA_FLAGS=""
VERA_FLAGS_FILE="${OS_ROOT}/system/vera/brief_flags.json"
if [[ -f "$VERA_FLAGS_FILE" ]]; then
  VERA_FLAGS=$(python3 - <<'PYEOF'
import json, sys
from datetime import datetime, timezone
try:
    data = json.loads(open("/opt/data/agentic-os-root/system/vera/brief_flags.json").read())
    generated = data.get("generated_at", "")
    if generated:
        from datetime import datetime
        import dateutil.parser
        dt = dateutil.parser.parse(generated)
        age_hours = (datetime.now(dt.tzinfo) - dt).total_seconds() / 3600
        if age_hours > 24:
            sys.exit(0)
    flags = data.get("flags", [])
    for f in flags:
        print(f"- {f}")
except Exception:
    pass
PYEOF
  )
  if [[ -n "$VERA_FLAGS" ]]; then
    echo "$LOG_TAG Vera flags loaded: $(echo "$VERA_FLAGS" | wc -l) item(s)"
  fi
fi
```

Add `$VERA_FLAGS` to the prompt's SYSTEM FLAGS section (already present from prior session work) and update the brief instructions:

In the prompt, replace:
```
--- SYSTEM FLAGS ---
$AUDIT_FLAG
```
with:
```
--- SYSTEM FLAGS ---
$AUDIT_FLAG
$VERA_FLAGS
```

Update brief instruction line for system flags:
```
- If SYSTEM FLAGS has content, add a ⚙️ System section listing each flag as a bullet. If empty, omit entirely.
```

- [ ] **Step 4: Add crontab entries**

```bash
crontab -l > /tmp/cron_vera_backup.txt
cat >> /tmp/cron_vera_backup.txt << 'EOF'
*/10 6-14 * * * TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
0 * * * * TZ=America/Edmonton /opt/data/projects/scripts/orchestrator.sh >> /opt/data/agentic-os-root/system/logs/vera.log 2>&1
EOF
crontab /tmp/cron_vera_backup.txt
crontab -l | grep orchestrator
```

Expected: two lines containing `orchestrator.sh`.

- [ ] **Step 5: Run sync_workspace.py to register orchestrator project**

```bash
python3 /opt/data/agentic-os-root/system/scripts/sync_workspace.py
```

Expected: `symlink created: .../workspace/orchestrator`, `agent yaml written: agents/system_vera.yaml`, `memory stub written`.

- [ ] **Step 6: Commit**

```bash
cd /opt/data/agentic-os-root
git add system/manifest.json system/vera/state.json projects/scripts/daily_brief.sh
git commit -m "feat: Vera registration — manifest, crontab, daily brief integration"
```

---

### Task 11: Smoke Test

**Files:** None modified — verification only.

- [ ] **Step 1: Run full test suite**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/ -v
```

Expected: all tests PASS, 0 failures.

- [ ] **Step 2: Run orchestrator.py and verify state.json**

```bash
OS_ROOT=/opt/data/agentic-os-root python3 /opt/data/agentic-os-root/system/scripts/orchestrator.py
cat /opt/data/agentic-os-root/system/vera/state.json
```

Expected: `last_pass` is a recent unix timestamp; no Python exceptions in output.

- [ ] **Step 3: Verify vera in workspace and agents/**

```bash
ls /opt/data/agentic-os-root/workspace/orchestrator
ls /opt/data/agentic-os-root/agents/system_vera.yaml
```

Expected: both exist.

- [ ] **Step 4: Verify crontab has both entries**

```bash
crontab -l | grep orchestrator
```

Expected: two lines — `*/10 6-14 * * *` and `0 * * * *`.

- [ ] **Step 5: Verify log file is written on next invocation**

```bash
OS_ROOT=/opt/data/agentic-os-root /opt/data/projects/scripts/orchestrator.sh
tail -5 /opt/data/agentic-os-root/system/logs/vera.log
```

Expected: `[vera] === vera end ===` in log tail.

- [ ] **Step 6: Final commit**

```bash
cd /opt/data/agentic-os-root
git add -A
git commit -m "feat: Vera orchestrator — complete implementation"
```
