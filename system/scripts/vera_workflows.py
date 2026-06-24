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


WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
}
