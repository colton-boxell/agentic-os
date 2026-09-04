#!/usr/bin/env python3
"""Vera — Agentic OS Orchestrator. Stateless sense→decide→act loop."""

from __future__ import annotations
import json, os, shlex, subprocess, sys, tempfile, time, logging, uuid, yaml
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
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
    "last_learnings_review": None,
    "throttle": {},
    "daily_triggers": {},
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
    audit_critical_pending: bool = False


def load_vera_state(os_root: str) -> dict:
    path = Path(os_root) / "system" / "vera" / "state.json"
    if not path.exists():
        return dict(DEFAULT_VERA_STATE)
    try:
        data = json.loads(path.read_text())
        # fill any missing keys from defaults
        return {**DEFAULT_VERA_STATE, **data}
    except Exception as exc:
        # A reset wipes throttles and daily trigger counters, so make it loud.
        print(f"[vera] ERROR: state.json unreadable ({exc}); resetting to defaults", flush=True)
        return dict(DEFAULT_VERA_STATE)


def save_vera_state(os_root: str, state: dict) -> None:
    path = Path(os_root) / "system" / "vera" / "state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    # unique temp file per process: concurrent passes must not share a tmp path
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state-", suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        fh.write(json.dumps(state, indent=2))
    os.replace(tmp, path)


_RECENCY_WINDOW = 100   # lines to inspect when no run markers are found
_SUCCESS_PATTERNS = ("pass complete", "complete", "done", "[INFO]")
_ERROR_PATTERNS   = ("[ERROR]", "ERROR:")


def _parse_consecutive_failures(log_path: Path) -> tuple[str, int]:
    """Return (last_outcome, consecutive_failure_count) from a log file.

    Strategy:
    1. Try splitting on "start ===" / "Starting " markers (for scripts that emit them).
    2. If no markers found, fall back to recency windowing: examine only the last
       _RECENCY_WINDOW lines so a stale historical ERROR cannot poison current health.
    """
    if not log_path.exists():
        return "unknown", 0
    lines = [l.strip() for l in log_path.read_text().splitlines() if l.strip()]
    if not lines:
        return "unknown", 0

    def line_has_error(line: str) -> bool:
        return any(p in line for p in _ERROR_PATTERNS)

    def run_failed(run_lines: list[str]) -> bool:
        return any(line_has_error(l) for l in run_lines)

    # ── Strategy 1: marker-based run segmentation ─────────────────────────────
    runs: list[list[str]] = []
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

    # Only use marker-based result when at least two runs exist (i.e. markers were
    # actually found and split the log) OR the single run does not contain the
    # entire file collapsed by absence of markers.  We detect the collapse case by
    # checking whether any line in the single "run" is itself a marker line.
    has_markers = len(runs) > 1 or (
        len(runs) == 1 and any(
            "start ===" in l or "Starting " in l.lower()
            for l in runs[0]
        )
    )

    if has_markers:
        last_outcome = "failure" if run_failed(runs[-1]) else "success"
        failures = 0
        for run in reversed(runs):
            if run_failed(run):
                failures += 1
            else:
                break
        return last_outcome, failures

    # ── Strategy 2: recency-based window (no run markers present) ─────────────
    # Examine the last _RECENCY_WINDOW lines.  Within that window, find the index
    # of the LAST error line and the LAST success-indicator line.  If a success
    # indicator appears after the last error (or there are no errors), the agent
    # is healthy.  This prevents a stale historical ERROR from poisoning current
    # health when recent lines show successful completion.
    window = lines[-_RECENCY_WINDOW:]

    last_error_idx = -1
    last_success_idx = -1
    for i, line in enumerate(window):
        if line_has_error(line):
            last_error_idx = i
        elif any(p.lower() in line.lower() for p in _SUCCESS_PATTERNS):
            last_success_idx = i

    if last_error_idx == -1:
        # No errors in recent window at all.
        return "success", 0

    if last_success_idx > last_error_idx:
        # A success indicator appeared after the most recent error — healthy.
        return "success", 0

    # Most recent status is an error with no subsequent success indicator.
    return "failure", 1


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


@dataclass
class Action:
    id: str
    action_type: str
    params: dict
    reason: str
    throttle_minutes: int = 0
    propose_after_recurrences: int = 0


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
    start = sh * 60 + sm
    end = eh * 60 + em
    if start <= end:
        return start <= current <= end
    return current >= start or current <= end


def _is_throttled(agent_id: str, throttle_minutes: int, vera_state: dict) -> bool:
    throttle = vera_state.get("throttle", {})
    last_fail_ts = throttle.get(agent_id)
    if last_fail_ts is None:
        return False
    return (time.time() - last_fail_ts) < throttle_minutes * 60


def _check_daily_trigger_limit(rule_id: str, max_daily_triggers: int, vera_state: dict) -> bool:
    """Check if rule has exceeded daily trigger limit. Returns True if firing is allowed."""
    if max_daily_triggers <= 0:
        return True

    daily_triggers = vera_state.get("daily_triggers", {})
    today = datetime.now(timezone.utc).date().isoformat()

    rule_entry = daily_triggers.get(rule_id, {})
    rule_date = rule_entry.get("date")
    rule_count = rule_entry.get("count", 0)

    # If date mismatch, reset counter (new day)
    if rule_date != today:
        return True

    # Check if we've exceeded the limit
    return rule_count < max_daily_triggers


def _increment_daily_trigger(rule_id: str, vera_state: dict) -> None:
    """Increment daily trigger counter for a rule."""
    daily_triggers = vera_state.setdefault("daily_triggers", {})
    today = datetime.now(timezone.utc).date().isoformat()

    rule_entry = daily_triggers.get(rule_id, {"date": today, "count": 0})
    rule_date = rule_entry.get("date")

    # Reset if date changed
    if rule_date != today:
        rule_entry = {"date": today, "count": 0}

    rule_entry["count"] = rule_entry.get("count", 0) + 1
    daily_triggers[rule_id] = rule_entry


def _recurrence_count(rule_id: str, vera_state: dict, window_hours: float = 168) -> int:
    """How many times this rule has already fired within the trailing window."""
    cutoff = time.time() - window_hours * 3600
    return sum(
        1 for t in vera_state.get("triggers_issued", [])
        if t.get("id") == rule_id and t.get("at", 0) >= cutoff
    )


def _project_for_agent(agent_id: str, os_root: str) -> str:
    """Manifest project for an agent id, so a proposal lands on the right kanban board."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    if not manifest_path.exists():
        return "system"
    try:
        manifest = json.loads(manifest_path.read_text())
    except Exception:
        return "system"
    return manifest.get("agents", {}).get(agent_id, {}).get("project", "system")


def _maybe_propose_recurring(action: Action, vera_state: dict, os_root: str) -> None:
    """If an alert keeps firing without the underlying issue clearing, turn the
    noise into a reviewable kanban task instead of repeating the alert forever."""
    if action.propose_after_recurrences <= 0:
        return
    occurrences = _recurrence_count(action.id, vera_state) + 1  # +1: this fire, not yet recorded
    if occurrences < action.propose_after_recurrences:
        return
    proposed = vera_state.setdefault("proposed", {})
    last_proposed = proposed.get(action.id)
    if last_proposed and (time.time() - last_proposed) < 24 * 3600:
        return  # already raised a card for this recurring issue in the last day

    agent_id = action.params.get("agent") or action.params.get("agent_id") or "executive.orchestrator"
    project = _project_for_agent(agent_id, os_root)
    subject = f"Recurring alert '{action.id}' fired {occurrences}x — {action.reason}"
    try:
        result = subprocess.run(
            [sys.executable, str(Path(os_root) / "system" / "scripts" / "bus.py"), "propose",
             "--from", "executive.orchestrator", "--project", project,
             "--subject", subject[:200],
             "--body", action.params.get("message", action.reason)],
            capture_output=True, timeout=15, cwd=os_root,
            env={**os.environ, "OS_ROOT": os_root},
        )
        if result.returncode == 0:
            proposed[action.id] = time.time()
            log.info(f"{LOG_TAG} [{action.id}] proposed kanban task (occurrences={occurrences})")
        else:
            log.error(f"{LOG_TAG} [{action.id}] propose failed: {result.stderr.decode(errors='replace')[:200]}")
    except Exception as e:
        log.error(f"{LOG_TAG} [{action.id}] propose exception: {e}")


def evaluate_trigger(trigger: dict, state: SystemState, os_root: str) -> tuple[bool, dict]:
    """Return (fires, extra_params). extra_params passed into Action.params."""
    t_type = trigger["type"]

    if t_type == "file_nonempty":
        path = Path(os_root) / trigger["path"]
        if not path.exists():
            return False, {}
        if path.is_dir():
            # A directory's st_size (one block, e.g. 4096 on ext4) is never
            # <= 2, so falling through to the file-size fallback below would
            # make this fire unconditionally forever (confirmed 2026-09-02:
            # secops_inbox_pending pointed this at system/bus/secops/inbox/
            # and fired on every Vera pass regardless of actual content).
            fires = any(path.iterdir())
            return fires, {}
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
        agent_filter = trigger.get("agent_filter")
        candidates = (
            [state.agents[agent_filter]]
            if agent_filter and agent_filter in state.agents
            else list(state.agents.values())
        )
        failing = [a for a in candidates if a.consecutive_failures >= threshold]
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

    if t_type == "audit_critical":
        if not state.audit_critical_pending:
            return False, {}
        min_age = trigger.get("min_age_hours", 0)
        if min_age and state.audit_last_run is not None:
            age_hours = (time.time() - state.audit_last_run) / 3600
            if age_hours < min_age:
                return False, {}
        return True, {}

    if t_type == "log_stale":
        import re
        path = Path(os_root) / trigger["path"]
        if not path.exists():
            return True, {}  # no log at all → daemon never started
        pattern = re.compile(trigger["pattern"])
        # ponytail: only scan the last 64KB — heartbeats are frequent, full log can be MBs
        with open(path, "rb") as f:
            f.seek(max(0, path.stat().st_size - 65536))
            tail = f.read().decode(errors="replace")
        last_ts = None
        for line in tail.splitlines():
            if pattern.search(line) and line.startswith("["):
                try:
                    last_ts = datetime.strptime(
                        line[1:line.index("]")].replace("T", " "),
                        "%Y-%m-%d %H:%M:%S",
                    )
                except ValueError:
                    continue
        if last_ts is None:
            return True, {}  # no matching line in recent history → stale
        age_min = (datetime.now() - last_ts).total_seconds() / 60
        return age_min >= trigger["max_age_minutes"], {}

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
        # daily trigger limit check
        max_daily = rule.get("max_daily_triggers", 0)
        if max_daily > 0:
            if not _check_daily_trigger_limit(rule["id"], max_daily, state.vera_state):
                log.info(f"{LOG_TAG} [{rule['id']}] daily limit ({max_daily}) exceeded — skipping")
                continue
        params = {**rule.get("action", {}), **extra}
        actions.append(Action(
            id=rule["id"],
            action_type=rule["action"]["type"],
            params=params,
            reason=rule.get("reason", ""),
            throttle_minutes=rule.get("throttle_minutes", 0),
            propose_after_recurrences=rule.get("propose_after_recurrences", 0),
        ))
    return actions


def sense(os_root: str) -> SystemState:
    """Build SystemState from file reads. No Hermes calls."""
    manifest_path = Path(os_root) / "system" / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text())
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse manifest.json: {e}; proceeding with empty manifest")
    manifest_agents = manifest.get("agents", {})

    vera_state = load_vera_state(os_root)
    agents: dict[str, AgentState] = {}

    for agent_id, agent_cfg in manifest_agents.items():
        log_rel = (agent_cfg.get("automation") or {}).get("log") or f"system/logs/{agent_id}.log"
        log_path = Path(os_root) / log_rel
        last_run_flag = Path(os_root) / f"data/{agent_cfg.get('project') or agent_id}/.last_run"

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

    # check SUGGESTIONS.md for unresolved CRITICAL status
    audit_critical_pending = False
    suggestions_path = Path(os_root) / "data" / "audit" / "SUGGESTIONS.md"
    if suggestions_path.exists():
        try:
            audit_critical_pending = "**Overall Status: CRITICAL" in suggestions_path.read_text()
        except Exception:
            audit_critical_pending = False

    return SystemState(
        agents=agents,
        vector_index_age_hours=vector_age_hours,
        pending_registration_nonempty=pending_nonempty,
        audit_last_run=audit_last_run,
        audit_critical_pending=audit_critical_pending,
        current_time=time.time(),
        vera_state=vera_state,
    )


def append_to_md(path: str, header: str, body: str) -> None:
    """Append a dated section to a markdown file."""
    # Mirror of _append_to_md in vera_workflows.py — kept separate to avoid circular import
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


def _clear_brief_flags(os_root: str) -> None:
    """Reset brief_flags.json at start of each Vera pass."""
    path = Path(os_root) / "system" / "vera" / "brief_flags.json"
    if path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"flags": [], "generated_at": ""}, indent=2))
        os.replace(tmp, path)


def act(actions: list[Action], state: SystemState, os_root: str) -> None:
    """Execute each action. Import workflows lazily to avoid circular deps."""
    from vera_workflows import WORKFLOW_HANDLERS

    vera_state = state.vera_state

    # Clear brief flags at start of each pass — write_brief_flag accumulates within this pass only
    _clear_brief_flags(os_root)

    for action in actions:
        log.info(f"{LOG_TAG} [{action.id}] {action.action_type} — {action.reason}")

        if action.action_type == "brief_flag":
            msg = action.params.get("message", action.reason)
            write_brief_flag(os_root, msg)

        elif action.action_type == "memory_flag":
            memory_path = str(Path(OS_ROOT) / "memory" / "agents" / "executive.orchestrator.md")
            today = datetime.now(EDMONTON).strftime("%Y-%m-%d")
            append_to_md(
                memory_path,
                f"## [{today}] {action.id}",
                f"- {action.params.get('message', action.reason)}",
            )

        elif action.action_type == "trigger_script":
            script = action.params["script"]
            agent_id = action.params.get("agent", "unknown")
            run_id = str(uuid.uuid4())
            log.info(f"{LOG_TAG} Triggering {agent_id} via {script} (run_id={run_id})")
            argv = shlex.split(script)
            if not os.path.isabs(argv[0]):
                # rules.yaml/PROJECT.yaml paths may be OS_ROOT-relative
                argv[0] = os.path.join(os_root, argv[0])
            try:
                proc = subprocess.Popen(
                    argv,
                    env={
                        **os.environ,
                        "HERMES_HOME": "/opt/data",
                        "OS_ROOT": os_root,
                        "AOS_RUN_ID": run_id,
                        "AOS_AGENT_ID": agent_id,
                    },
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                log.info(f"{LOG_TAG} {agent_id} launched in background (pid={proc.pid}, run_id={run_id})")
            except OSError as e:
                log.error(f"{LOG_TAG} trigger_script {agent_id} failed: {e}")
                continue
            if action.throttle_minutes > 0:
                vera_state.setdefault("throttle", {})[action.params.get("agent", action.id)] = time.time()
            _increment_daily_trigger(action.id, vera_state)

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
            _increment_daily_trigger(action.id, vera_state)

        elif action.action_type == "telegram_alert":
            msg = action.params.get("message", action.reason)
            try:
                subprocess.run(
                    ["/opt/data/agentic-os-root/system/scripts/send_telegram.sh", msg],
                    timeout=15,
                    capture_output=True,
                )
                log.info(f"{LOG_TAG} Telegram alert sent: {msg[:100]}")
            except Exception as e:
                log.error(f"{LOG_TAG} Telegram alert failed: {e}")
            if action.throttle_minutes > 0:
                vera_state.setdefault("throttle", {})[action.params.get("agent", action.id)] = time.time()
            _increment_daily_trigger(action.id, vera_state)
            _maybe_propose_recurring(action, vera_state, os_root)

        vera_state.setdefault("triggers_issued", []).append({
            "id": action.id,
            "at": time.time(),
            "reason": action.reason,
        })
        vera_state["triggers_issued"] = vera_state["triggers_issued"][-50:]


def main() -> int:
    os_root = os.environ.get("OS_ROOT", OS_ROOT)
    log.info(f"{LOG_TAG} === vera start ===")
    log.info(f"{LOG_TAG} OS_ROOT={os_root}")

    try:
        state = sense(os_root)
        log.info(
            f"{LOG_TAG} Sensed {len(state.agents)} agents, "
            f"audit_last_run={state.audit_last_run}, "
            f"audit_critical={state.audit_critical_pending}, "
            f"pending={state.pending_registration_nonempty or state.audit_critical_pending}"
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
