"""Vera — Hermes workflow handlers."""
from __future__ import annotations
import fcntl, json, os, re, subprocess, sys, time, logging
from typing import Any
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo(os.environ.get("VERA_TZ", "America/Edmonton"))
LOG_TAG = "[vera]"
OS_ROOT = os.environ.get("OS_ROOT", str(Path(__file__).parent.parent.parent))
PROJECTS_ROOT = os.path.join(OS_ROOT, "workspace")
ORCHESTRATOR_SOUL = os.path.join(PROJECTS_ROOT, "orchestrator", "SOUL.md")
ORCHESTRATOR_MEMORY = os.path.join(PROJECTS_ROOT, "orchestrator", "MEMORY.md")

log = logging.getLogger(__name__)


def _strip_json_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        raw = "\n".join(lines).strip()
    return raw


def call_hermes(prompt: str) -> str:
    """Call hermes_lite.py (OpenRouter free tier). Returns stdout. Raises on failure."""
    scripts_dir = str(Path(__file__).parent)
    hermes_lite = os.path.join(scripts_dir, "hermes_lite.py")
    python = sys.executable
    result = subprocess.run(
        [python, hermes_lite, "-q", prompt],
        capture_output=True, text=True, timeout=300,
        env={**os.environ},
    )
    if result.returncode != 0:
        raise RuntimeError(f"hermes_lite exited {result.returncode}: {result.stderr[:2000]}")
    output = result.stdout.strip()
    if not output:
        raise RuntimeError("hermes_lite returned empty response")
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
    p = Path(ORCHESTRATOR_SOUL)
    return p.read_text() if p.exists() else "You are Vera, the agentic OS orchestrator."


def _load_goal() -> str:
    p = Path(OS_ROOT) / "GOAL.md"
    return p.read_text() if p.exists() else ""


def _today() -> str:
    return datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")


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
    """Distil SUGGESTIONS.md audit findings into per-agent LEARNINGS.md files."""
    suggestions_path = Path(os_root) / "data" / "audit" / "SUGGESTIONS.md"
    if not suggestions_path.exists():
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
            f"{soul}\n\n---\n\n"
            "TASK: You are reviewing a code audit report (SUGGESTIONS.md). "
            "Identify which agents or projects each finding implicates. "
            "Return a JSON object mapping agent_id to a list of distilled findings "
            "(max 3 bullets per agent, one sentence each, no verbatim quotes).\n\n"
            "Registered agent IDs: " + ", ".join(known_ids) + "\n\n"
            f"SUGGESTIONS.md:\n{unmatched_text}\n\n"
            "Return ONLY valid JSON. Example: "
            '{"example.agent": ["Float arithmetic lacks Decimal in strategy.py"]}'
        )
        try:
            raw = call_hermes(prompt)
            raw = _strip_json_fences(raw)
            routing = json.loads(raw)
        except (json.JSONDecodeError, RuntimeError) as e:
            log.exception(f"{LOG_TAG} learnings_routing: hermes/parse failed — {e}")
            vera_state["audit_last_processed"] = time.time()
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
            continue
        bullets = "\n".join(f"- {f}" for f in findings[:3])
        _append_to_md(learnings_path, f"## [Vera — {today} | Source: audit]", bullets)
        written.append(agent_id)

    vera_state["audit_last_processed"] = time.time()
    summary = f"Routed {len(written)} agent(s): {', '.join(written)}" if written else "No findings routed"
    _append_to_md(ORCHESTRATOR_MEMORY, f"## [{today}] learnings_routing", f"- {summary}")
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


def failure_diagnosis(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Diagnose a failing agent using hermes_lite. Write to MEMORY.md."""
    agent_id = params.get("agent_id", "unknown")
    today = _today()
    soul = _load_soul()

    cfg = _MANIFEST.get("agents", {}).get(agent_id, {})
    log_rel = cfg.get("automation", {}).get("log", f"system/logs/{agent_id}.log")
    log_path = Path(os_root) / log_rel
    soul_path = Path(cfg.get("soul", "")) if cfg.get("soul") else None

    log_tail = "\n".join(log_path.read_text().splitlines()[-50:]) if log_path.exists() else ""
    agent_soul = soul_path.read_text()[:2000] if soul_path and soul_path.exists() else ""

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
            "Diagnose from the log. Return JSON with keys: agent_id, failure_mode, "
            "likely_cause, recommended_action. One sentence per value.\n\n"
            f"AGENT SOUL:\n{agent_soul}\n\nLOG (last 50 lines):\n{log_tail}\n\n"
            "Return ONLY valid JSON."
        )

        try:
            raw = call_hermes(prompt)
            diagnosis = json.loads(_strip_json_fences(raw))
        except Exception as e:
            log.error(f"{LOG_TAG} failure_diagnosis: hermes/parse failed — {e}")
            vera_state.setdefault("throttle", {})[agent_id] = time.time()
            return f"failed: {e}"

    entry = (
        f"- Failure mode: {diagnosis.get('failure_mode', 'unknown')}\n"
        f"- Likely cause: {diagnosis.get('likely_cause', 'unknown')}\n"
        f"- Recommended action: {diagnosis.get('recommended_action', 'investigate logs')}"
    )
    _append_to_md(ORCHESTRATOR_MEMORY, f"## [Failure Diagnosis — {today} | Agent: {agent_id}]", entry)
    vera_state.setdefault("throttle", {})[agent_id] = time.time()
    return f"Diagnosed {agent_id}: {diagnosis.get('failure_mode', 'unknown')}"


# ── Workflow 3: cross_agent_synthesis ─────────────────────────────────────────

def cross_agent_synthesis(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Read all agent MEMORY.md files. Synthesise cross-domain patterns."""
    today = _today()
    soul = _load_soul()
    manifest_path = Path(os_root) / "system" / "manifest.json"
    agent_memories: dict[str, str] = {}
    try:
        manifest = json.loads(manifest_path.read_text())
        for aid, cfg in manifest.get("agents", {}).items():
            memory = cfg.get("memory")
            if memory and Path(memory).exists():
                agent_memories[aid] = memory
    except Exception:
        pass

    if not agent_memories:
        vera_state["last_synthesis"] = time.time()
        return "no agent memories found"

    memories_block = ""
    for aid, mem_path in agent_memories.items():
        try:
            memories_block += f"\n### {aid}\n{Path(mem_path).read_text()[:3000]}\n"
        except Exception:
            continue

    goal = _load_goal()
    goal_block = f"OS GOAL:\n{goal[:1000]}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n{goal_block}"
        "TASK: Read the MEMORY.md files from all active agents. "
        "Identify cross-domain patterns, correlations, or compounding risks. "
        "Return JSON with two keys:\n"
        '  "findings": array (max 3) of {finding, agents_implicated, recommended_action};\n'
        '  "proposed_workflows": array (max 3) of {name, purpose, trigger, agents_involved, first_step}.\n\n'
        f"AGENT MEMORIES:\n{memories_block}\n\nReturn ONLY valid JSON."
    )

    try:
        raw = call_hermes(prompt)
        parsed = json.loads(_strip_json_fences(raw))
    except Exception as e:
        log.error(f"{LOG_TAG} cross_agent_synthesis: hermes/parse failed — {e}")
        vera_state["last_synthesis"] = time.time()
        return f"failed: {e}"

    findings = parsed.get("findings", []) if isinstance(parsed, dict) else parsed
    proposals = parsed.get("proposed_workflows", []) if isinstance(parsed, dict) else []

    lines = [f"# Cross-Agent Synthesis — {today}\n"]
    for i, f in enumerate(findings[:3], 1):
        lines.append(f"## Finding {i}")
        lines.append(f"**Pattern:** {f.get('finding', '')}")
        lines.append(f"**Agents:** {', '.join(f.get('agents_implicated', []))}")
        lines.append(f"**Recommended:** {f.get('recommended_action', '')}\n")

    report_path = Path(os_root) / "data" / "vera" / f"synthesis_{today}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines))

    vera_state["last_synthesis"] = time.time()
    summary = f"Synthesis complete — {len(findings)} finding(s), {len(proposals)} proposal(s)"
    _append_to_md(ORCHESTRATOR_MEMORY, f"## [{today}] cross_agent_synthesis", f"- {summary}")
    return summary


# ── Workflow 4: agent_health_report ───────────────────────────────────────────

def agent_health_report(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Synthesise all LEARNINGS + prior syntheses into a monthly health report."""
    today = _today()
    soul = _load_soul()

    learnings_block = ""
    for agent_id, path in MANIFEST_AGENT_LEARNINGS.items():
        if Path(path).exists():
            try:
                learnings_block += f"\n### {agent_id} LEARNINGS\n{Path(path).read_text()[:2000]}\n"
            except Exception:
                continue

    vera_data = Path(os_root) / "data" / "vera"
    synthesis_block = ""
    if vera_data.exists():
        for r in sorted(vera_data.glob("synthesis_*.md"), reverse=True)[:3]:
            try:
                synthesis_block += f"\n{r.read_text()[:1500]}\n"
            except Exception:
                continue

    goal = _load_goal()
    goal_block = f"OS GOAL:\n{goal[:1000]}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n{goal_block}"
        "TASK: Monthly health report for the agentic OS. "
        "Assess each agent (healthy / degrading / needs attention). "
        "Identify 2-3 systemic patterns. Recommend 1-3 structural improvements. "
        "Format as markdown with these exact headers:\n"
        "## System Status: [Healthy/Needs Attention/Degraded]\n"
        "## Agent Assessments\n## Systemic Patterns\n## Recommendations (Next 30 Days)\n\n"
        f"AGENT LEARNINGS:\n{learnings_block}\n\nRECENT SYNTHESES:\n{synthesis_block}"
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
    _append_to_md(ORCHESTRATOR_MEMORY, f"## [{today}] agent_health_report", "- Report written")
    return f"Monthly health report written → data/vera/health_report.md"


# ── Workflow 5: learnings_implementation ──────────────────────────────────────

def learnings_implementation(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Scan LEARNINGS.md files for promotable entries and propose SOUL.md changes.
    CONSTRAINT: Proposals only. No direct file modifications."""
    today = _today()
    promotable: dict[str, list[str]] = {}

    for agent_id, learnings_path in MANIFEST_AGENT_LEARNINGS.items():
        p = Path(learnings_path)
        if not p.exists():
            continue
        text = p.read_text()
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

        block_bullets = [[l.strip() for l in b if l.strip().startswith("-")] for b in blocks]
        all_bullets = [b for block in block_bullets for b in block]
        agent_promotable: list[str] = []

        for b in all_bullets:
            if "[PROMOTE]" in b:
                orig = b.lstrip("- ").strip()
                if orig not in agent_promotable:
                    agent_promotable.append(orig)

        seen: dict[str, int] = {}
        for block in block_bullets:
            for norm in set(b.lstrip("- ").strip().lower() for b in block):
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
        vera_state["last_learnings_review"] = time.time()
        return "no promotable entries found"

    report_path = Path(os_root) / "data" / "vera" / f"proposed_changes_{today}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# Learnings Implementation — Proposed Changes\n**Generated:** {today}\n"]
    for agent_id, entries in promotable.items():
        lines.append(f"\n## {agent_id}")
        for e in entries:
            lines.append(f"- {e}")
        lines.append("> Human approval required before implementation.")
    report_path.write_text("\n".join(lines))

    vera_state["last_learnings_review"] = time.time()
    n = len(promotable)
    summary = f"LEARNINGS review: {n} agent(s) have promotable entries → proposed_changes_{today}.md — human approval required before any change."
    _append_to_md(ORCHESTRATOR_MEMORY, f"## [{today}] learnings_implementation", f"- {summary}")
    return summary


# ── Workflow 6: bus_routing ────────────────────────────────────────────────────

BUS_ROOT = os.path.join(OS_ROOT, "system", "bus")
SCRIPTS_DIR = os.path.join(OS_ROOT, "system", "scripts")
MAX_BUS_MESSAGES_PER_PASS = 5
RFC_WINDOW_SECONDS = 2 * 10 * 60


def _bus_move_processed(msg_path: Path) -> None:
    processed = msg_path.parent.parent / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    try:
        msg_path.rename(processed / msg_path.name)
    except FileNotFoundError:
        log.warning(f"{LOG_TAG} bus: {msg_path.name} already moved — skipped")


def _bus_send(payload: dict) -> bool:
    tmp = Path(BUS_ROOT) / f".vera-{payload['id']}.json"
    tmp.write_text(json.dumps(payload))
    try:
        res = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS_DIR, "bus.py"), "send", str(tmp)],
            capture_output=True, text=True, timeout=30)
        return res.returncode == 0
    finally:
        tmp.unlink(missing_ok=True)


def _invoke_agent(agent_id: str, entry: dict, msg: dict) -> bool:
    invoke = entry.get("invoke") or {}
    if invoke.get("script"):
        res = subprocess.run([invoke["script"]], capture_output=True, text=True,
                             timeout=600, env={**os.environ, "BUS_MESSAGE": json.dumps(msg)})
        return res.returncode == 0
    if invoke.get("prompt"):
        soul_path = entry.get("soul") or ""
        soul = Path(soul_path).read_text() if soul_path and Path(soul_path).exists() else ""
        try:
            reply = call_hermes(
                f"You are {entry.get('persona') or entry.get('name') or agent_id}. "
                f"Your SOUL:\n{soul[:6000]}\n\nA bus message arrived:\n{json.dumps(msg, indent=1)}\n\n"
                "Respond with your memo body only (plain text). Advisory only — no external actions.")
        except Exception as exc:
            log.warning(f"{LOG_TAG} bus: inference unavailable for {agent_id} ({exc}) — left for retry")
            return False
        if not reply:
            return False
        return _bus_send({
            "id": f"re-{msg['id']}-{int(time.time())}", "from": agent_id, "to": msg["from"],
            "subject": f"Re: {msg['subject']}", "body": reply.strip()[:4000],
            "thread": msg.get("thread") or msg["id"], "type": "memo",
            "ts": datetime.now(LOCAL_TZ).isoformat()})
    log.warning(f"{LOG_TAG} bus: {agent_id} has no invoke entry — message left in inbox")
    return False


def bus_routing(state: Any, vera_state: dict, os_root: str, params: dict) -> str:
    """Deterministic bus pass: route RFCs, run board gateway, trigger agents."""
    agents = _load_manifest().get("agents", {})
    routed = rfcs = 0
    bus = Path(BUS_ROOT)

    open_dir = bus / "_open"
    for rfc_path in sorted(open_dir.glob("*.json")) if open_dir.exists() else []:
        try:
            rfc = json.loads(rfc_path.read_text())
        except Exception:
            continue
        if time.time() - rfc_path.stat().st_mtime < RFC_WINDOW_SECONDS:
            subprocess.run([sys.executable, os.path.join(SCRIPTS_DIR, "consult_router.py"), str(rfc_path)],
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
                       "ts": datetime.now(LOCAL_TZ).isoformat()})
        processed = open_dir / "processed"
        processed.mkdir(exist_ok=True)
        try:
            rfc_path.rename(processed / rfc_path.name)
        except FileNotFoundError:
            pass

    board_inbox = bus / "board" / "inbox"
    if board_inbox.exists() and any(board_inbox.glob("*.json")):
        gw = os.path.join(SCRIPTS_DIR, "board_gateway.sh")
        subprocess.run([gw], capture_output=True, text=True, timeout=120)
        subprocess.run([gw, "--timeout-check"], capture_output=True, text=True, timeout=120)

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
                continue
            if _invoke_agent(agent_id, entry, msg):
                _bus_move_processed(msg_path)
                routed += 1

    vera_state["bus_last_route"] = time.time()
    summary = f"bus_routing: {routed} message(s) routed, {rfcs} RFC(s) circulated"
    log.info(f"{LOG_TAG} {summary}")
    return summary


WORKFLOW_HANDLERS: dict = {
    "learnings_routing": learnings_routing,
    "failure_diagnosis": failure_diagnosis,
    "cross_agent_synthesis": cross_agent_synthesis,
    "learnings_implementation": learnings_implementation,
    "agent_health_report": agent_health_report,
    "bus_routing": bus_routing,
}
