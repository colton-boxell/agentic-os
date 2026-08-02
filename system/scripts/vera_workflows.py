"""Vera — Hermes workflow handlers."""
from __future__ import annotations
import fcntl, json, os, re, subprocess, time, logging, yaml
from typing import Any
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

EDMONTON = ZoneInfo("America/Edmonton")
LOG_TAG = "[vera]"
OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
PROJECTS_ROOT = os.path.join(OS_ROOT, "workspace")
SOUL_PATH = f"{PROJECTS_ROOT}/orchestrator/SOUL.md"
MEMORY_PATH = f"{PROJECTS_ROOT}/orchestrator/MEMORY.md"

log = logging.getLogger(__name__)


def _strip_json_fences(raw: str) -> str:
    """Remove markdown code fences from Hermes JSON responses."""
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        # remove first line (```json or ```) and last line (```)
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        raw = "\n".join(lines).strip()
    return raw


def call_hermes(prompt: str, model: str | None = None) -> str:
    """Call Hermes with plain mode. Returns stdout. Raises on failure."""
    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    cmd = [hermes_bin, "chat", "-Q", "-q", prompt]
    if model:
        cmd += ["-m", model]
    result = subprocess.run(
        cmd,
        capture_output=True, text=True, timeout=300,
        env={**os.environ, "HERMES_HOME": "/opt/data"},
    )
    if result.returncode != 0:
        raise RuntimeError(f"Hermes exited {result.returncode}: {result.stderr[:2000]}")
    output = result.stdout.strip()
    if not output:
        raise RuntimeError("Hermes returned empty response")
    return output


def _append_to_md(path: str, header: str, body: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as lock_fd:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        existing = p.read_text() if p.exists() else ""
        tmp = p.with_suffix(".tmp")
        tmp.write_text(existing + f"\n{header}\n{body}\n")
        os.replace(tmp, p)
        fcntl.flock(lock_fd, fcntl.LOCK_UN)


def _load_soul() -> str:
    p = Path(SOUL_PATH)
    return p.read_text() if p.exists() else "You are Vera, the agentic OS orchestrator."


def _load_goal() -> str:
    p = Path(OS_ROOT) / "GOAL.md"
    return p.read_text() if p.exists() else ""


def _today() -> str:
    return datetime.now(EDMONTON).strftime("%Y-%m-%d")


# Load manifest once at import time; used by helpers and learnings map.
def _load_manifest() -> dict:
    manifest_path = Path(OS_ROOT) / "system" / "manifest.json"
    if not manifest_path.exists():
        return {}
    try:
        return json.loads(manifest_path.read_text())
    except json.JSONDecodeError as e:
        log.error(f"[vera] Manifest corrupt: {e}")
        raise


_MANIFEST: dict = _load_manifest()


def get_learnings_map() -> dict[str, str]:
    """Load manifest on demand and return agent_id → LEARNINGS.md path map."""
    manifest = _load_manifest()
    result: dict[str, str] = {}
    for agent_id, cfg in manifest.get("agents", {}).items():
        soul = cfg.get("soul", "")
        if soul:
            project_dir = str(Path(soul).parent)
            learnings = Path(project_dir) / "LEARNINGS.md"
            result[agent_id] = str(learnings)
    return result


# Map agent_id → absolute path of LEARNINGS.md.
# Built from _MANIFEST at import time; can be patched in tests.
def _build_learnings_map() -> dict[str, str]:
    result = {}
    for agent_id, cfg in _MANIFEST.get("agents", {}).items():
        soul = cfg.get("soul", "")
        if soul:
            project_dir = str(Path(soul).parent)
            learnings = Path(project_dir) / "LEARNINGS.md"
            result[agent_id] = str(learnings)
    return result


MANIFEST_AGENT_LEARNINGS: dict[str, str] = _build_learnings_map()


# ── Workflow 1: learnings_routing ──────────────────────────────────────────────

def learnings_routing(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Distil SUGGESTIONS.md findings into per-agent LEARNINGS.md files."""
    suggestions_path = Path(os_root) / "data" / "audit" / "SUGGESTIONS.md"
    if not suggestions_path.exists():
        log.warning(f"{LOG_TAG} learnings_routing: SUGGESTIONS.md not found")
        vera_state["audit_last_processed"] = time.time()
        return "no SUGGESTIONS.md found"

    suggestions = suggestions_path.read_text()
    soul = _load_soul()
    today = _today()

    # ── Keyword pre-filter: assign lines that name a known agent_id directly ──
    known_ids = list(MANIFEST_AGENT_LEARNINGS.keys())
    keyword_routing: dict[str, list[str]] = {}
    unmatched_lines: list[str] = []
    for line in suggestions.splitlines():
        matched_ids = [aid for aid in known_ids if aid in line]
        if matched_ids:
            for aid in matched_ids:
                keyword_routing.setdefault(aid, []).append(line.strip())
        else:
            unmatched_lines.append(line)

    routing: dict[str, list[str]] = {}
    if unmatched_lines:
        unmatched_text = "\n".join(unmatched_lines)
        prompt = (
            f"{soul}\n\n"
            "---\n\n"
            "TASK: You are reviewing a code audit report (SUGGESTIONS.md) produced by Cass "
            "(code_audit.cass). Identify which agents or projects each finding implicates. "
            "Return a JSON object mapping agent_id to a list of distilled findings "
            "(max 3 bullets per agent, one sentence each, no verbatim quotes).\n\n"
            "Registered agent IDs: " + ", ".join(known_ids) + "\n\n"
            f"SUGGESTIONS.md:\n{unmatched_text}\n\n"
            "Return ONLY valid JSON. Example: "
            '{"trading.counsel": ["Float arithmetic lacks Decimal in strategy.py"]}'
        )
        try:
            # structured output → os-precision combo (OS convention)
            raw = call_hermes(prompt, model="os-precision")
            # strip markdown fences if present
            raw = _strip_json_fences(raw)
            routing = json.loads(raw)
        except (json.JSONDecodeError, RuntimeError) as e:
            # Do NOT stamp audit_last_processed — leave the flag "unprocessed"
            # so flag_newer_than_state retries on the next pass.
            log.exception(f"{LOG_TAG} learnings_routing: hermes/parse failed — {e}")
            raise

    # Merge: keyword results base, Hermes results extend (Hermes wins by appending last)
    for aid, findings in keyword_routing.items():
        if aid in routing:
            routing[aid] = findings + routing[aid]
        else:
            routing[aid] = findings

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

_KNOWN_PATTERNS = [
    (r"ImportError|ModuleNotFoundError",
     "import_error", "Missing Python dependency", "pip install the missing module; check requirements"),
    (r"FileNotFoundError|No such file or directory",
     "missing_file", "Expected file or directory not found", "Verify path config and that upstream steps have run"),
    (r"ConnectionRefusedError|Connection refused",
     "connection_refused", "Network target unreachable", "Check the service is running and port is open"),
    (r"HTTP 4[0-9][0-9]|status.code.*4[0-9][0-9]",
     "http_client_error", "HTTP client error from external API", "Check API credentials and request format"),
    (r"HTTP 5[0-9][0-9]|status.code.*5[0-9][0-9]",
     "http_server_error", "External API returned server error", "Check service status; retry later"),
    (r"TimeoutError|timed out|timeout",
     "timeout", "Operation exceeded time limit", "Increase timeout or reduce payload size"),
    (r"PermissionError|Permission denied",
     "permission_error", "Filesystem permission denied", "Check file ownership and chmod on the target path"),
    (r"JSONDecodeError|json.decoder|invalid json",
     "json_parse_error", "Received malformed JSON", "Log and inspect raw response; check upstream output format"),
    (r"OPENROUTER_API_KEY|api_key.*not set|no API key",
     "missing_api_key", "OPENROUTER_API_KEY not set", "Export OPENROUTER_API_KEY in the environment or .env file"),
]


def _get_agent_log_path(os_root: str, agent_id: str) -> str:
    """Return absolute path to agent's log file."""
    try:
        cfg = _MANIFEST.get("agents", {}).get(agent_id, {})
        log_rel = cfg.get("automation", {}).get("log", f"system/logs/{agent_id}.log")
        return str(Path(os_root) / log_rel)
    except Exception:
        return str(Path(os_root) / f"system/logs/{agent_id}.log")


# eng.platform incident response: known failure signatures with a safe, idempotent,
# non-code-editing remediation. Anything not matched here is NOT deterministic —
# it escalates to a human/interactive session via Telegram instead of being guessed at.
# Add entries only for fixes already validated as safe to re-run unattended.
_DETERMINISTIC_FIXES = [
    {
        "id": "restart_omniroute",
        "match": lambda log_tail: bool(re.search(r"20128|omniroute", log_tail, re.IGNORECASE))
        and bool(re.search(r"Connection refused|ECONNREFUSED|connection_refused", log_tail, re.IGNORECASE)),
        "description": "OmniRoute proxy unreachable on 127.0.0.1:20128",
        "action": lambda os_root: ["bash", f"{os_root}/system/scripts/omniroute_setup.sh", "--skip-smoke"],
    },
]


def _attempt_deterministic_fix(os_root: str, log_tail: str) -> dict | None:
    """Try each registered fix in order. Return a result dict if one matched, else None."""
    for fix in _DETERMINISTIC_FIXES:
        if not fix["match"](log_tail):
            continue
        argv = fix["action"](os_root)
        try:
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=120)
            return {
                "id": fix["id"],
                "description": fix["description"],
                "success": proc.returncode == 0,
                "output": (proc.stdout or proc.stderr or "")[-500:],
            }
        except Exception as e:
            return {"id": fix["id"], "description": fix["description"], "success": False, "output": str(e)}
    return None


def _get_agent_project_dir(os_root: str, agent_id: str) -> str:
    """Return absolute path to agent's project directory (from SOUL.md path)."""
    try:
        cfg = _MANIFEST.get("agents", {}).get(agent_id, {})
        soul = cfg.get("soul", "")
        if soul:
            return str(Path(soul).parent)
    except Exception:
        pass
    return str(Path(PROJECTS_ROOT) / agent_id.split(".")[0])


def failure_diagnosis(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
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

    # Pre-scan log_tail for known error patterns before calling Hermes.
    diagnosis: dict | None = None
    for pattern, failure_mode, likely_cause, recommended_action in _KNOWN_PATTERNS:
        if re.search(pattern, log_tail, re.IGNORECASE):
            diagnosis = {
                "agent_id": agent_id,
                "failure_mode": failure_mode,
                "likely_cause": likely_cause,
                "recommended_action": recommended_action,
            }
            break

    if diagnosis is None:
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
            raw = _strip_json_fences(raw)
            diagnosis = json.loads(raw)
        except Exception as e:
            log.error(f"{LOG_TAG} failure_diagnosis: hermes/parse failed — {e}")
            vera_state.setdefault("throttle", {})[agent_id] = time.time()
            return f"failed: {e}"

    # eng.platform incident response: try a known-safe fix before escalating.
    fix_result = _attempt_deterministic_fix(os_root, log_tail)

    entry_lines = [
        f"- Failure mode: {diagnosis.get('failure_mode', 'unknown')}",
        f"- Likely cause: {diagnosis.get('likely_cause', 'unknown')}",
        f"- Recommended action: {diagnosis.get('recommended_action', 'investigate logs')}",
    ]
    if fix_result:
        status = "auto-fixed" if fix_result["success"] else "fix attempted, failed"
        entry_lines.append(f"- eng.platform: {status} — {fix_result['description']} ({fix_result['id']})")
    _append_to_md(
        MEMORY_PATH,
        f"## [Failure Diagnosis — {today} | Agent: {agent_id}]",
        "\n".join(entry_lines),
    )

    vera_state.setdefault("throttle", {})[agent_id] = time.time()

    if fix_result and fix_result["success"]:
        summary = f"eng.platform auto-fixed {agent_id}: {fix_result['description']}"
        log.info(f"{LOG_TAG} failure_diagnosis: {summary}")
        return summary

    # No deterministic fix (or the fix failed) — not safe to guess further. Escalate.
    escalation = (
        f"🔧 eng.platform: {agent_id} has failed 3+ consecutive runs.\n"
        f"Failure mode: {diagnosis.get('failure_mode', 'unknown')} — {diagnosis.get('likely_cause', 'unknown')}\n"
    )
    if fix_result:
        escalation += f"Auto-fix attempted ({fix_result['id']}) but failed. "
    escalation += "No deterministic fix available — needs an interactive session."
    try:
        subprocess.run(
            [f"{os_root}/system/scripts/send_telegram.sh", escalation],
            timeout=15, capture_output=True,
        )
    except Exception as e:
        log.error(f"{LOG_TAG} failure_diagnosis: telegram escalation failed — {e}")

    summary = f"Escalated {agent_id}: {diagnosis.get('failure_mode', 'unknown')}"
    log.info(f"{LOG_TAG} failure_diagnosis: {summary}")
    return summary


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

    goal = _load_goal()
    goal_block = f"NORTH STAR (GOAL.md):\n{goal}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n"
        f"{goal_block}"
        "TASK: Read the MEMORY.md files from all active agents below. "
        "Identify cross-domain patterns, correlations, or compounding risks that "
        "no single agent can see. Anchor findings to the north-star goals above "
        "where relevant — surface anything that accelerates or threatens Tier 1 "
        "($160k–$200k combined income).\n"
        "Return a JSON object with two keys:\n"
        '  "findings": array (max 3) of {finding, agents_implicated, recommended_action} '
        "— only genuinely cross-domain findings, skip single-agent issues;\n"
        '  "proposed_workflows": array (max 3) of {name, purpose, trigger, '
        "agents_involved, first_step} — NEW automations composable from the "
        "existing agents above that would advance lifestyle optimization, "
        "financial planning, or digital wealth creation. Only propose workflows "
        "the existing agents and data files could actually support.\n\n"
        f"AGENT MEMORIES:\n{memories_block}\n\n"
        "Return ONLY valid JSON."
    )

    try:
        raw = call_hermes(prompt)
        raw = _strip_json_fences(raw)
        parsed = json.loads(raw)
    except Exception as e:
        log.error(f"{LOG_TAG} cross_agent_synthesis: hermes/parse failed — {e}")
        vera_state["last_synthesis"] = time.time()
        return f"failed: {e}"

    # new shape: {"findings": [...], "proposed_workflows": [...]}; legacy: bare array
    if isinstance(parsed, dict):
        findings = parsed.get("findings", [])
        proposals = parsed.get("proposed_workflows", [])
    else:
        findings, proposals = parsed, []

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

    n_props = 0
    if proposals:
        plines = [f"# Proposed Workflows — {today}\n",
                  "New automations Vera suggests composing from existing agents. "
                  "Human review required before any implementation.\n"]
        for i, p in enumerate(proposals[:3], 1):
            plines.append(f"## Proposal {i}: {p.get('name', 'unnamed')}")
            plines.append(f"**Purpose:** {p.get('purpose', '')}")
            plines.append(f"**Trigger:** {p.get('trigger', '')}")
            plines.append(f"**Agents:** {', '.join(p.get('agents_involved', []))}")
            plines.append(f"**First step:** {p.get('first_step', '')}\n")
        proposals_path = Path(os_root) / "data" / "vera" / f"proposals_{today}.md"
        proposals_path.write_text("\n".join(plines))
        # stable pointer for daily_brief (brief_flags.json is cleared every pass)
        (Path(os_root) / "data" / "vera" / ".latest_proposals").write_text(
            str(proposals_path) + "\n"
        )
        n_props = len(proposals[:3])

    vera_state["last_synthesis"] = time.time()
    summary = (f"Synthesis complete — {len(findings)} finding(s), "
               f"{n_props} workflow proposal(s) → {report_path.name}")
    _append_to_md(MEMORY_PATH, f"## [{today}] cross_agent_synthesis", f"- {summary}")
    log.info(f"{LOG_TAG} {summary}")
    return summary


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

    goal = _load_goal()
    goal_block = f"NORTH STAR (GOAL.md):\n{goal}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n"
        f"{goal_block}"
        "TASK: Produce a monthly health report for the agentic OS. "
        "Assess each agent (healthy / degrading / needs attention). "
        "Identify 2-3 systemic patterns. Recommend 1-3 structural improvements "
        "that move the system closer to the north-star goals above. "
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


# ── Workflow 5: learnings_implementation ──────────────────────────────────────

def learnings_implementation(state, vera_state: dict, os_root: str, params: dict) -> str:
    # CONSTRAINT: This workflow proposes changes only.
    # It MUST NOT modify SOUL.md, script files, or any agent config directly.
    # All proposals require explicit human approval before implementation.
    """Scan LEARNINGS.md files for promotable entries and propose SOUL.md changes."""
    today = _today()

    # Collect promotable entries per agent
    promotable: dict[str, list[str]] = {}

    for agent_id, learnings_path in MANIFEST_AGENT_LEARNINGS.items():
        p = Path(learnings_path)
        if not p.exists():
            continue

        text = p.read_text()

        # Split into section blocks by ## headers
        blocks: list[list[str]] = []
        current_block: list[str] = []
        for line in text.splitlines():
            if line.startswith("##"):
                if current_block:
                    blocks.append(current_block)
                current_block = [line]
            else:
                current_block.append(line)
        if current_block:
            blocks.append(current_block)

        # Extract bullet lines per block
        block_bullets: list[list[str]] = []
        for block in blocks:
            bullets = [l.strip() for l in block if l.strip().startswith("-")]
            block_bullets.append(bullets)

        all_bullets = [b for block in block_bullets for b in block]
        agent_promotable: list[str] = []

        # Promotable by [PROMOTE] tag
        for b in all_bullets:
            if "[PROMOTE]" in b:
                orig = b.lstrip("- ").strip()
                if orig not in agent_promotable:
                    agent_promotable.append(orig)

        # Promotable by appearing in 3+ distinct section blocks (fuzzy: lowercase stripped)
        seen: dict[str, int] = {}
        for block in block_bullets:
            block_normalized = set(b.lstrip("- ").strip().lower() for b in block)
            for norm in block_normalized:
                seen[norm] = seen.get(norm, 0) + 1

        for norm, count in seen.items():
            if count >= 3:
                for b in all_bullets:
                    if b.lstrip("- ").strip().lower() == norm:
                        orig = b.lstrip("- ").strip()
                        if orig not in agent_promotable:
                            agent_promotable.append(orig)
                        break

        if agent_promotable:
            promotable[agent_id] = agent_promotable

    if not promotable:
        log.info(f"{LOG_TAG} learnings_implementation: no promotable entries found")
        vera_state["last_learnings_review"] = time.time()
        return "no promotable entries found"

    # Write proposed_changes file directly from promotable entries (no LLM rephrasing)
    report_path = Path(os_root) / "data" / "vera" / f"proposed_changes_{today}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [f"# Learnings Implementation — Proposed Changes\n**Generated:** {today}\n"]
    for agent_id, entries in promotable.items():
        lines.append(f"\n## {agent_id}")
        for e in entries:
            lines.append(f"- {e}")
        lines.append("> Human approval required before implementation.")

    report_path.write_text("\n".join(lines))

    n = len(promotable)
    vera_state["last_learnings_review"] = time.time()
    summary = (
        f"LEARNINGS review: {n} agent(s) have promotable entries → "
        f"proposed_changes_{today}.md — human approval required before any change."
    )
    _append_to_md(MEMORY_PATH, f"## [{today}] learnings_implementation", f"- {summary}")
    log.info(f"{LOG_TAG} {summary}")
    return summary


BUS_ROOT = os.path.join(OS_ROOT, "system", "bus")
SCRIPTS_DIR = os.path.join(OS_ROOT, "system", "scripts")
MAX_BUS_MESSAGES_PER_PASS = 5
RFC_WINDOW_SECONDS = 2 * 10 * 60  # two Vera passes: silence = no objection


def _bus_move_processed(msg_path: Path) -> None:
    processed = msg_path.parent.parent / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    try:
        msg_path.rename(processed / msg_path.name)
    except FileNotFoundError:
        # An overlapping pass already moved it — skip, log, never crash the pass.
        log.warning(f"{LOG_TAG} bus: {msg_path.name} already moved — skipped")


def _bus_send(payload: dict) -> bool:
    """Deliver a message via bus.py (the single validation source). True on success."""
    tmp = Path(BUS_ROOT) / f".vera-{payload['id']}.json"
    tmp.write_text(json.dumps(payload))
    try:
        res = subprocess.run(
            [os.path.join(SCRIPTS_DIR, "bus.py"), "send", str(tmp)],
            capture_output=True, text=True, timeout=30)
        return res.returncode == 0
    finally:
        tmp.unlink(missing_ok=True)


_BUS_MAX_RETRIES = 5   # max failed Hermes attempts per message before quarantine


def _invoke_agent(agent_id: str, entry: dict, msg: dict,
                  vera_state: dict | None = None) -> bool:
    """Trigger the recipient's invoke entry for one message. True if handled.

    For prompt-invoked agents, tracks failed Hermes attempts in
    vera_state["bus_retry_counts"][msg_id].  After _BUS_MAX_RETRIES failures
    the message is quarantined (returns True so the caller moves it out of the
    inbox) and an ERROR is logged.  Counters are cleared on success.
    """
    # memo/verdict messages are already replies — acking them with another
    # reply-memo is what causes the reply-to-a-reply ping-pong (each hop
    # re-wraps the id as re-<id>-<ts>, growing without bound). Only
    # request-shaped messages (rfc, request, task_proposal, ...) get a
    # drafted response; anything else is terminal. Checked here (before the
    # invoke-shape dispatch below) so it applies to script/automation/no-invoke
    # recipients too, not just prompt-invoked ones.
    #
    # Age-gated: an agent's own invoke script may still be polling its inbox
    # for this exact reply (e.g. contracting.scanner's _await_reply loop), so
    # only sweep memo/verdict messages older than an hour — comfortably past
    # any in-process poll window and no faster than Vera's own bus cadence.
    if msg.get("type") in ("memo", "verdict"):
        msg_id = msg.get("id", "unknown")
        try:
            age = (datetime.now(EDMONTON) - datetime.fromisoformat(msg["ts"])).total_seconds()
        except (KeyError, ValueError, TypeError):
            age = float("inf")   # unparseable/missing/naive ts — don't strand it forever
        if age < 3600:
            return False
        log.info(f"{LOG_TAG} bus: {agent_id} received {msg.get('type')} {msg_id} "
                  "— delivered, no reply (terminal message type)")
        return True

    invoke = entry.get("invoke") or entry.get("automation") or {}
    if invoke.get("script"):
        # PROJECT.yaml invoke paths may be OS_ROOT-relative (e.g. sales agents)
        script = invoke["script"]
        if not os.path.isabs(script):
            script = os.path.join(OS_ROOT, script)
        try:
            res = subprocess.run([script], capture_output=True, text=True,
                                 timeout=600, env={**os.environ, "BUS_MESSAGE": json.dumps(msg)})
        except (OSError, subprocess.SubprocessError) as exc:
            log.warning(f"{LOG_TAG} bus: invoke script failed for {agent_id} ({exc}) "
                        "— message left in inbox")
            return False
        return res.returncode == 0
    if invoke.get("prompt"):
        msg_id = msg.get("id", "unknown")

        # Initialise retry-count store if absent (additive, backward-compatible).
        if vera_state is None:
            vera_state = {}
        retry_counts: dict = vera_state.setdefault("bus_retry_counts", {})

        # Check quarantine threshold before attempting.
        if retry_counts.get(msg_id, 0) >= _BUS_MAX_RETRIES:
            log.error(
                f"{LOG_TAG} bus: message {msg_id} for {agent_id} exceeded "
                f"{_BUS_MAX_RETRIES} failed Hermes attempts — quarantining"
            )
            retry_counts.pop(msg_id, None)   # clean up counter
            return True   # caller moves message to processed / dead-letter

        soul_path = entry.get("soul") or ""
        soul = Path(soul_path).read_text() if soul_path and Path(soul_path).exists() else ""
        try:
            reply = call_hermes(
                f"You are {entry.get('persona') or entry.get('name') or agent_id}. "
                f"Your SOUL:\n{soul[:6000]}\n\nA bus message arrived:\n{json.dumps(msg, indent=1)}\n\n"
                "Respond with your memo body only (plain text). Advisory only — no external actions.")
        except Exception as exc:  # judgment-node fallback: skip, log, never act
            retry_counts[msg_id] = retry_counts.get(msg_id, 0) + 1
            remaining = _BUS_MAX_RETRIES - retry_counts[msg_id]
            log.warning(
                f"{LOG_TAG} bus: hermes unavailable for {agent_id} ({exc}) "
                f"— attempt {retry_counts[msg_id]}/{_BUS_MAX_RETRIES} "
                f"({remaining} left before quarantine)"
            )
            return False
        if not reply:
            retry_counts[msg_id] = retry_counts.get(msg_id, 0) + 1
            log.warning(
                f"{LOG_TAG} bus: hermes returned empty reply for {agent_id} "
                f"— attempt {retry_counts[msg_id]}/{_BUS_MAX_RETRIES}"
            )
            return False

        # Success — clean up retry counter.
        retry_counts.pop(msg_id, None)
        return _bus_send({
            "id": f"re-{msg['id']}-{int(time.time())}", "from": agent_id, "to": msg["from"],
            "subject": f"Re: {msg['subject']}", "body": reply.strip()[:4000],
            "thread": msg.get("thread") or msg["id"], "type": "memo",
            "ts": datetime.now(EDMONTON).isoformat()})
    log.warning(f"{LOG_TAG} bus: {agent_id} has no invoke entry — message left in inbox")
    return False


def bus_routing(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Deterministic bus pass: route _open RFCs, run the board gateway, trigger
    recipients' invoke entries. The LLM appears only inside _invoke_agent for
    prompt-invoked recipients; every failure path leaves the message in place
    for the next pass (skip, log, never act)."""
    agents = _load_manifest().get("agents", {})
    routed = rfcs = 0
    bus = Path(BUS_ROOT)

    # 1) Open-channel RFCs: fresh → consult_router delivers copies;
    #    past-window with no threaded reply → no-objection verdict to originator.
    open_dir = bus / "_open"
    for rfc_path in sorted(open_dir.glob("*.json")) if open_dir.exists() else []:
        try:
            rfc = json.loads(rfc_path.read_text())
        except Exception:
            log.warning(f"{LOG_TAG} bus: unreadable RFC {rfc_path.name} — skipped")
            continue
        if time.time() - rfc_path.stat().st_mtime < RFC_WINDOW_SECONDS:
            subprocess.run([os.path.join(SCRIPTS_DIR, "consult_router.py"), str(rfc_path)],
                           capture_output=True, text=True, timeout=120)
            rfcs += 1
            continue
        originator = rfc.get("from", "")
        origin_inbox = bus / originator / "inbox"
        replies = [p for p in origin_inbox.glob("*.json")
                   if rfc["id"] in p.read_text()] if origin_inbox.exists() else []
        if not replies and originator in agents:
            _bus_send({"id": f"noobj-{rfc['id']}", "from": "system.vera", "to": originator,
                       "subject": f"No objection: {rfc.get('subject', '')}",
                       "body": "RFC window closed with no memos — stamped no-objection.",
                       "thread": rfc["id"], "type": "verdict",
                       "ts": datetime.now(EDMONTON).isoformat()})
        processed = open_dir / "processed"
        processed.mkdir(exist_ok=True)
        try:
            rfc_path.rename(processed / rfc_path.name)
        except FileNotFoundError:
            log.warning(f"{LOG_TAG} bus: RFC {rfc_path.name} already moved — skipped")

    # 2) Board gateway: mirror unhandled requests to Telegram, apply safe-default timeouts.
    board_inbox = bus / "board" / "inbox"
    if board_inbox.exists() and any(board_inbox.glob("*.json")):
        gw = os.path.join(SCRIPTS_DIR, "board_gateway.sh")
        subprocess.run([gw], capture_output=True, text=True, timeout=120)
        subprocess.run([gw, "--timeout-check"], capture_output=True, text=True, timeout=120)

    # 3) Ordinary inboxes: bounded per pass so a flood can't exhaust free-tier inference.
    for inbox in sorted(bus.glob("*/inbox")):
        agent_id = inbox.parent.name
        if agent_id in ("_open", "board"):
            continue
        entry = agents.get(agent_id)
        if not entry:
            continue
        for msg_path in sorted(inbox.glob("*.json")):
            if routed >= MAX_BUS_MESSAGES_PER_PASS:
                break
            try:
                msg = json.loads(msg_path.read_text())
            except Exception:
                log.warning(f"{LOG_TAG} bus: unreadable message {msg_path.name} — skipped")
                continue
            if _invoke_agent(agent_id, entry, msg, vera_state=vera_state):
                _bus_move_processed(msg_path)
                routed += 1

    vera_state["bus_last_route"] = time.time()
    summary = f"bus_routing: {routed} message(s) routed, {rfcs} RFC(s) circulated"
    log.info(f"{LOG_TAG} {summary}")
    return summary


def credential_completed(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    root = Path(os_root)
    flag_path = root / "data" / "career" / "milestone_completed.json"

    try:
        flag = json.loads(flag_path.read_text())
    except FileNotFoundError:
        log.warning("[vera] credential_completed: flag file missing — already processed?")
        return "credential_completed: flag already gone, nothing to do"

    milestone_id = flag.get("id", "unknown")
    milestone_name = flag.get("name", milestone_id)
    completed_at = flag.get("at", _today())

    # Check if the entire phase is now done.
    roadmap_path = root / "workspace" / "career" / "credentials" / "ROADMAP.yaml"
    phase_complete = False
    completed_phase = None
    if roadmap_path.exists():
        try:
            roadmap = yaml.safe_load(roadmap_path.read_text()) or {}
            milestones = roadmap.get("milestones", [])
            this_phase = next(
                (m.get("phase") for m in milestones if m.get("id") == milestone_id), None
            )
            if this_phase:
                completed_phase = this_phase
                phase_milestones = [m for m in milestones if m.get("phase") == this_phase]
                phase_complete = all(m.get("status") == "done" for m in phase_milestones)
        except Exception as e:
            log.warning(f"[vera] credential_completed: ROADMAP parse error — {e}")

    # Cascade 1: STRATEGY.md — append phase-complete note if phase unlocked.
    if phase_complete and completed_phase:
        strategy_path = str(root / "workspace" / "career" / "STRATEGY.md")
        _append_to_md(
            strategy_path,
            f"## Phase Completed: {completed_phase} ({_today()})",
            f"All milestones in the `{completed_phase}` phase are marked done.\n"
            f"Credential that sealed the phase: **{milestone_name}** (completed {completed_at[:10]}).",
        )
        log.info(f"[vera] credential_completed: phase '{completed_phase}' complete — STRATEGY.md updated")

    # Cascade 2: career long-term memory.
    career_memory_path = str(root / "memory" / "long-term" / "career.md")
    _append_to_md(
        career_memory_path,
        f"### {_today()} — Credential completed",
        f"**{milestone_name}** (id: `{milestone_id}`, at: {completed_at[:10]})"
        + (f"\nPhase `{completed_phase}` now fully complete." if phase_complete else ""),
    )

    # Cascade 3: Telegram notification.
    msg = f"✅ Credential earned: {milestone_name}"
    if phase_complete and completed_phase:
        msg += f" — phase '{completed_phase}' complete!"
    telegram_sh = os.path.join(os_root, "system", "scripts", "send_telegram.sh")
    try:
        subprocess.run([telegram_sh, msg], capture_output=True, text=True, timeout=30)
        log.info(f"[vera] credential_completed: Telegram sent — {msg}")
    except Exception as e:
        log.warning(f"[vera] credential_completed: Telegram failed — {e}")

    # Clear the Vera trigger so the rule can fire again next completion.
    try:
        flag_path.unlink()
    except FileNotFoundError:
        pass

    summary = f"credential_completed: '{milestone_name}' processed"
    if phase_complete and completed_phase:
        summary += f", phase '{completed_phase}' sealed"
    log.info(f"[vera] {summary}")
    return summary


WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
    "cross_agent_synthesis": cross_agent_synthesis,
    "learnings_implementation": learnings_implementation,
    "agent_health_report": agent_health_report,
    "bus_routing": bus_routing,
    "credential_completed": credential_completed,
}
