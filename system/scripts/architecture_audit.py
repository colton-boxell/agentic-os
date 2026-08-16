#!/usr/bin/env python3
"""
architecture_audit.py — checks registered projects against ARCHITECTURE.md's
six tenets. Callable at registration (sync_workspace.py) and standalone.

Usage:
  architecture_audit.py --project <name>
  architecture_audit.py --all
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")
_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
_WORKSPACE = _OS_ROOT / "workspace"
_MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
_GAPS_PATH = _OS_ROOT / "system" / "logs" / "architecture_gaps.jsonl"

sys.path.insert(0, str(Path(__file__).parent))
import sync_workspace as sw  # noqa: E402 — reuse PROJECT.yaml parsing, don't duplicate it

_VALID_RECOVERY_BEHAVIORS = {"retry_safe", "resume_from_checkpoint"}
_AUTONOMOUS_AUTHORITIES = {"autonomous_governed", "autonomous_paper_only"}
_AUTONOMY_CAPABILITY_HINTS = ("external_action", "self_modify_propose", "task_execution")


def check_agent(rec: dict, manifest_entry: dict, project_root: Path) -> list:
    """Evaluate one agent record (as returned by sync_workspace.extract_agents)
    against the six tenets. Returns a list of gap dicts (no project/status/
    attempts — those are added by write_gaps)."""
    gaps = []
    scheduled = bool(rec.get("schedule") and rec.get("script"))

    # Idempotent
    if scheduled and not rec.get("idempotency_key"):
        gaps.append({"tenet": "idempotent", "check": "idempotency_key_missing",
                     "detail": "schedule+script set but no idempotency_key declared"})

    # Self-healing
    if scheduled:
        rb = rec.get("recovery_behavior")
        if rb not in _VALID_RECOVERY_BEHAVIORS:
            gaps.append({"tenet": "self_healing", "check": "recovery_behavior_missing",
                         "detail": f"recovery_behavior={rb!r}, must be one of {sorted(_VALID_RECOVERY_BEHAVIORS)}"})

    # Scalable
    if scheduled and not rec.get("scale_bound"):
        gaps.append({"tenet": "scalable", "check": "scale_bound_missing",
                     "detail": "schedule+script set but no scale_bound declared"})

    # Autonomous — authority label must be backed by a real capability
    authority = manifest_entry.get("authority", "")
    if authority in _AUTONOMOUS_AUTHORITIES:
        caps = manifest_entry.get("capabilities", []) or []
        if not any(any(hint in c for hint in _AUTONOMY_CAPABILITY_HINTS) for c in caps):
            gaps.append({"tenet": "autonomous", "check": "authority_capability_mismatch",
                         "detail": f"authority={authority!r} but capabilities={caps!r} lack a matching gate capability"})

    # Self-improving
    learnings_rel = rec.get("learnings")
    if not learnings_rel:
        gaps.append({"tenet": "self_improving", "check": "learnings_missing",
                     "detail": "no learnings field declared"})
    else:
        learnings_path = project_root / learnings_rel
        if not learnings_path.is_file():
            gaps.append({"tenet": "self_improving", "check": "learnings_missing",
                         "detail": f"learnings={learnings_rel!r} does not exist at {learnings_path}"})

    # Self-improving — an agent's SOUL.md must actually exist where declared.
    # (Catches typos/stale paths; the complementary "file exists but nothing
    # references it" case is caught project-wide by find_orphaned_souls.)
    soul_rel = rec.get("soul")
    if soul_rel:
        soul_path = project_root / soul_rel
        if not soul_path.is_file():
            gaps.append({"tenet": "self_improving", "check": "soul_missing",
                         "detail": f"soul={soul_rel!r} does not exist at {soul_path}"})

    # Extensible
    script = rec.get("script")
    if script and str(Path(script).resolve()).startswith(str((_OS_ROOT / "system" / "scripts").resolve())):
        gaps.append({"tenet": "extensible", "check": "script_in_shared_dir",
                     "detail": f"script={script!r} lives under system/scripts/ — project logic must live in the project's own tree"})

    return gaps


def find_orphaned_souls(project_root: Path, records: list) -> list:
    """A SOUL.md sitting on disk that no agent record references — the
    inverse of soul_missing. check_agent can only catch a *declared* path
    that's wrong; this catches a real file nobody wired up at all (the
    failure mode: an agent gets a SOUL.md written, the PROJECT.yaml record
    never gets the `soul:` line added). Projects with no registered agent yet
    (workspace_only stubs, pre-product) have nothing to wire a SOUL.md to —
    same skip check_agent already applies per-record, applied here project-wide."""
    if not any(rec.get("agent_id") for rec in records):
        return []
    declared = set()
    for rec in records:
        soul_rel = rec.get("soul")
        if soul_rel:
            declared.add((project_root / soul_rel).resolve())
    gaps = []
    for soul_path in project_root.rglob("SOUL.md"):
        if "kit" in soul_path.relative_to(project_root).parts:
            continue  # distributable template content (e.g. cto_new/kit/), not this OS's own agents
        if soul_path.resolve() not in declared:
            gaps.append({"tenet": "self_improving", "check": "soul_orphaned",
                         "agent_id": None,
                         "detail": f"{soul_path} exists but no agent record's "
                                   f"soul: field references it"})
    return gaps


def audit_project(project: str, workspace_dir: Path = _WORKSPACE, manifest: dict = None) -> list:
    manifest = manifest or {}
    manifest_agents = manifest.get("agents", {})
    project_root = workspace_dir / project
    pdata = sw.load_project_yaml(str(project_root))
    if pdata is None:
        return []
    records = sw.extract_agents(pdata)
    gaps = []
    for rec in records:
        agent_id = rec.get("agent_id")
        if not agent_id:
            continue  # workspace-only stub, nothing to check
        manifest_entry = manifest_agents.get(agent_id, {})
        for gap in check_agent(rec, manifest_entry, project_root):
            gaps.append({**gap, "project": project, "agent_id": agent_id})
    for gap in find_orphaned_souls(project_root, records):
        gaps.append({**gap, "project": project})
    return gaps


def write_gaps(project: str, gaps: list, gaps_path: Path = _GAPS_PATH) -> dict:
    """Append new open gaps; dedupe against already-open (project, tenet, check).
    Returns {"opened": n, "already_open": n}."""
    gaps_path.parent.mkdir(parents=True, exist_ok=True)
    existing_open = set()
    if gaps_path.exists():
        for line in gaps_path.read_text().splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("status") in ("open", "escalated"):
                existing_open.add((record["project"], record["tenet"], record["check"]))

    opened = 0
    already_open = 0
    now = datetime.now(_EDMONTON).isoformat()
    with gaps_path.open("a") as f:
        for gap in gaps:
            key = (gap["project"], gap["tenet"], gap["check"])
            if key in existing_open:
                already_open += 1
                continue
            record = {**gap, "first_seen": now, "attempts": 0, "status": "open"}
            f.write(json.dumps(record) + "\n")
            opened += 1
    return {"opened": opened, "already_open": already_open}


def audit_all(workspace_dir: Path = _WORKSPACE, manifest: dict = None, gaps_path: Path = _GAPS_PATH) -> dict:
    if manifest is None:
        try:
            manifest = json.loads(_MANIFEST_PATH.read_text())
        except Exception:
            manifest = {}
    results = {}
    if not workspace_dir.is_dir():
        return results
    for entry in sorted(os.listdir(workspace_dir)):
        if entry.startswith("."):
            continue
        project_root = workspace_dir / entry
        if not project_root.is_dir():
            continue
        gaps = audit_project(entry, workspace_dir, manifest)
        if gaps:
            write_gaps(entry, gaps, gaps_path)
        results[entry] = len(gaps)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project")
    p.add_argument("--all", action="store_true")
    args = p.parse_args()

    if not args.project and not args.all:
        print("Usage: architecture_audit.py --project <name> | --all", file=sys.stderr)
        sys.exit(1)

    manifest = json.loads(_MANIFEST_PATH.read_text()) if _MANIFEST_PATH.exists() else {}

    if args.all:
        results = audit_all(manifest=manifest)
        total = sum(results.values())
        for project, count in results.items():
            if count:
                print(f"{project}: {count} gap(s)")
        print(f"TOTAL: {total} gap(s) across {len(results)} project(s)")
    else:
        gaps = audit_project(args.project, manifest=manifest)
        if gaps:
            write_gaps(args.project, gaps)
        print(json.dumps(gaps, indent=2))
        print(f"{len(gaps)} gap(s)")


if __name__ == "__main__":
    main()
