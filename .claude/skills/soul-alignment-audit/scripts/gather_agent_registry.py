#!/usr/bin/env python3
"""Walk every workspace/*/PROJECT.yaml (single- and multi-agent variants) and
system/manifest.json, and print one JSON record per registered agent with
the fields a SOUL.md audit actually needs: tools, capabilities, boundaries,
schedule/script, the three tenet-declaration fields (idempotency_key,
recovery_behavior, scale_bound), authority, division, and the soul/learnings
paths. Also flags agents present in PROJECT.yaml but absent from
manifest.json (a real registration gap, not a SOUL.md problem, but worth
surfacing in the same pass since it explains why some agents look "orphaned").

Usage: python3 gather_agent_registry.py [--root /path/to/agentic-os-root]
Output: JSON array on stdout, one object per agent.
"""
import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("pyyaml required: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


def load_yaml(path: Path):
    try:
        with open(path) as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"warn: failed to parse {path}: {e}", file=sys.stderr)
        return None


def agent_record(a: dict, project_yaml_path: Path, project_dir: Path):
    soul = a.get("soul")
    soul_path = None
    if soul:
        soul_path = str((project_dir / soul).resolve()) if not soul.startswith("/") else soul
    return {
        "agent_id": a.get("agent_id"),
        "name": a.get("name"),
        "division": a.get("division"),
        "authority": a.get("authority"),
        "reports_to": a.get("reports_to"),
        "capabilities": a.get("capabilities", []),
        "boundaries": a.get("boundaries", []),
        "tools": a.get("tools"),  # None means "not declared" -- distinct from []
        "schedule": a.get("schedule"),
        "script": a.get("script"),
        "idempotency_key": a.get("idempotency_key"),
        "recovery_behavior": a.get("recovery_behavior"),
        "scale_bound": a.get("scale_bound"),
        "learnings": a.get("learnings"),
        "soul_path": soul_path or str((project_dir / "SOUL.md")),
        "source_project_yaml": str(project_yaml_path),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = Path(args.root).resolve()

    records = []
    for py in sorted(root.glob("workspace/**/PROJECT.yaml")):
        doc = load_yaml(py)
        if not doc:
            continue
        project_dir = py.parent
        if doc.get("status") == "workspace_only":
            records.append({
                "agent_id": None,
                "name": doc.get("name"),
                "status": "workspace_only",
                "source_project_yaml": str(py),
                "note": "no agent registered -- Tools/Tenets sections not applicable yet",
            })
            continue
        if "agents" in doc:  # multi-agent variant
            for a in doc["agents"]:
                records.append(agent_record(a, py, project_dir))
        elif "agent_id" in doc:  # single-agent variant
            records.append(agent_record(doc, py, project_dir))

    manifest_path = root / "system" / "manifest.json"
    manifest_ids = set()
    if manifest_path.exists():
        m = json.loads(manifest_path.read_text())
        agents = m.get("agents", m)
        manifest_ids = set(agents.keys()) if isinstance(agents, dict) else {
            a.get("agent_id") for a in agents
        }

    for r in records:
        if r.get("agent_id"):
            r["in_manifest_json"] = r["agent_id"] in manifest_ids

    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
