#!/usr/bin/env python3
"""
sync_workspace.py — nightly sync between /opt/data/projects/ and the agentic OS root.

For each project directory under PROJECTS_DIR (minus the exclusion list) this script:
  1. Creates a missing workspace symlink.
  2. Creates the data domain directory (if PROJECT.yaml declares data_domain).
  3. Writes/updates agents/<agent_id>.yaml for each agent in PROJECT.yaml.
  4. Patches manifest.json with agent + data_domain entries (additive, never clobber).
  5. Writes a long-term memory stub if none exists.
  6. Logs projects with no PROJECT.yaml to system/pending_registration.json.
  7. Logs everything with timestamps.

Idempotent and safe to run repeatedly. Exits 0 on success, 1 if any error occurred
(processing of remaining projects continues regardless).
"""

import json
import os
import sys
import datetime

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML is required (pip install pyyaml)\n")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECTS_DIR = "/opt/data/projects"
ROOT = "/opt/data/agentic-os-root"
WORKSPACE_DIR = os.path.join(ROOT, "workspace")
DATA_DIR = os.path.join(ROOT, "data")
AGENTS_DIR = os.path.join(ROOT, "agents")
MANIFEST_PATH = os.path.join(ROOT, "system", "manifest.json")
LONGTERM_DIR = os.path.join(ROOT, "memory", "long-term")
LOG_PATH = os.path.join(ROOT, "system", "logs", "sync_workspace.log")
PENDING_PATH = os.path.join(ROOT, "system", "pending_registration.json")

EXCLUDED = {
    "scripts",
    "graphify-out",
    "accounting_and_forecast_logs",
    "accounting_and_forecast_raw",
    "sentiment_state.json",
    "curiosity_physics",
    "fractal-reflectarray-explorer",
    "CLAUDE.md",
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
_LOG_FH = None


def _ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg, level="INFO"):
    line = "[{ts}] [{lvl}] {msg}".format(ts=_ts(), lvl=level, msg=msg)
    print(line)
    if _LOG_FH is not None:
        _LOG_FH.write(line + "\n")
        _LOG_FH.flush()


# ---------------------------------------------------------------------------
# Atomic writers
# ---------------------------------------------------------------------------
def atomic_write_text(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        fh.write(text)
    os.replace(tmp, path)


def atomic_write_json(path, data):
    atomic_write_text(path, json.dumps(data, indent=2) + "\n")


# ---------------------------------------------------------------------------
# PROJECT.yaml normalization
# ---------------------------------------------------------------------------
def load_project_yaml(project_root):
    """Return parsed PROJECT.yaml dict, or None if absent/unreadable."""
    path = os.path.join(project_root, "PROJECT.yaml")
    if not os.path.isfile(path):
        return None
    with open(path) as fh:
        return yaml.safe_load(fh) or {}


def extract_agents(pdata):
    """
    Normalize a PROJECT.yaml dict into a list of per-agent dicts.

    Returns a list of agent records. A record with agent_id == None is a
    workspace-only stub and yields no agent yaml / manifest entry.
    Project-level fields (data_domain, name) are merged down into each agent.
    """
    project_domain = pdata.get("data_domain")
    project_name = pdata.get("name")

    records = []
    if isinstance(pdata.get("agents"), list):
        for entry in pdata["agents"]:
            if not isinstance(entry, dict):
                continue
            rec = dict(entry)
            rec.setdefault("data_domain", project_domain)
            # Per-agent name falls back to project name.
            rec.setdefault("name", rec.get("agent_id") or project_name)
            records.append(rec)
    else:
        # Single-agent or workspace-only stub.
        rec = dict(pdata)
        rec["name"] = project_name or pdata.get("agent_id")
        rec["data_domain"] = project_domain
        records.append(rec)

    return records


def abs_from_root(project_root, rel):
    """Resolve a PROJECT.yaml-relative path to an absolute path, or None."""
    if not rel:
        return None
    if os.path.isabs(rel):
        return rel
    return os.path.normpath(os.path.join(project_root, rel))


# ---------------------------------------------------------------------------
# Step implementations
# ---------------------------------------------------------------------------
def ensure_symlink(project, project_root, counters):
    link = os.path.join(WORKSPACE_DIR, project)
    if os.path.islink(link):
        return
    if os.path.exists(link):
        log("workspace path exists but is not a symlink, skipping: {0}".format(link), "WARN")
        return
    try:
        os.symlink(project_root, link)
        log("symlink created: {0} -> {1}".format(link, project_root))
        counters["symlinks"] += 1
    except OSError as exc:
        log("failed to create symlink {0}: {1}".format(link, exc), "ERROR")
        counters["errors"] += 1


def ensure_data_dir(domain, counters):
    if not domain:
        return
    d = os.path.join(DATA_DIR, domain)
    if os.path.isdir(d):
        return
    try:
        os.makedirs(d, exist_ok=True)
        log("data dir created: {0}".format(d))
        counters["data_dirs"] += 1
    except OSError as exc:
        log("failed to create data dir {0}: {1}".format(d, exc), "ERROR")
        counters["errors"] += 1


def build_agent_yaml(rec, project, project_root):
    agent_id = rec["agent_id"]
    domain = rec.get("data_domain")
    soul = abs_from_root(project_root, rec.get("soul"))
    memory = abs_from_root(project_root, rec.get("memory"))
    learnings = abs_from_root(project_root, rec.get("learnings"))

    output_dir = os.path.join(DATA_DIR, domain) if domain else None
    doc = {
        "id": agent_id,
        "name": rec.get("name") or agent_id,
        "version": "1.0",
        "project": project,
        "soul": soul,
        "memory": memory,
        "learnings": learnings,
        "schedule": rec.get("schedule"),
        "script": rec.get("script"),
        "output_dir": output_dir,
        "log": os.path.join(ROOT, "system", "logs", "{0}.log".format(agent_id)),
        "capabilities": rec.get("capabilities") or [],
        "boundaries": rec.get("boundaries") or [],
    }
    if rec.get("tools"):
        doc["tools"] = rec["tools"]
    return doc


def write_agent_yaml(rec, project, project_root, counters):
    agent_id = rec.get("agent_id")
    if not agent_id:
        return  # workspace-only stub
    doc = build_agent_yaml(rec, project, project_root)
    # Filename: agent_id with dots -> underscores, matching storefront_scout.yaml.
    fname = agent_id.replace(".", "_") + ".yaml"
    path = os.path.join(AGENTS_DIR, fname)
    text = yaml.safe_dump(doc, default_flow_style=False, sort_keys=False)
    try:
        existing = None
        if os.path.isfile(path):
            with open(path) as fh:
                existing = fh.read()
        if existing == text:
            return
        atomic_write_text(path, text)
        log("agent yaml {0}: {1}".format("updated" if existing else "written", path))
        counters["agents"] += 1
    except OSError as exc:
        log("failed to write agent yaml {0}: {1}".format(path, exc), "ERROR")
        counters["errors"] += 1


def patch_manifest(records, counters):
    """Additively patch manifest.json with new agents and data_domains."""
    new_agents = [r for r in records if r.get("agent_id")]
    new_domains = {r["data_domain"] for r in records if r.get("data_domain")}
    if not new_agents and not new_domains:
        return

    try:
        with open(MANIFEST_PATH) as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        log("failed to read manifest {0}: {1}".format(MANIFEST_PATH, exc), "ERROR")
        counters["errors"] += 1
        return

    manifest.setdefault("agents", {})
    manifest.setdefault("data_domains", {})
    changed = False

    for rec in new_agents:
        agent_id = rec["agent_id"]
        if agent_id in manifest["agents"]:
            continue
        entry = {
            "name": rec.get("name") or agent_id,
            "project": rec.get("project_dir"),
            "soul": rec.get("soul_abs"),
            "memory": rec.get("memory_abs"),
            "capabilities": rec.get("capabilities") or [],
            "status": "active",
        }
        if rec.get("schedule") or rec.get("script"):
            entry["automation"] = {
                "script": rec.get("script"),
                "schedule": rec.get("schedule"),
                "log": "system/logs/{0}.log".format(agent_id),
            }
        manifest["agents"][agent_id] = entry
        log("manifest: added agent {0}".format(agent_id))
        counters["manifest"] += 1
        changed = True

    for domain in sorted(new_domains):
        if domain in manifest["data_domains"]:
            continue
        manifest["data_domains"][domain] = os.path.join(DATA_DIR, domain) + "/"
        log("manifest: added data_domain {0}".format(domain))
        counters["manifest"] += 1
        changed = True

    if changed:
        try:
            atomic_write_json(MANIFEST_PATH, manifest)
            log("manifest written: {0}".format(MANIFEST_PATH))
        except OSError as exc:
            log("failed to write manifest {0}: {1}".format(MANIFEST_PATH, exc), "ERROR")
            counters["errors"] += 1


def ensure_memory_stub(project, pdata, counters):
    path = os.path.join(LONGTERM_DIR, "{0}.md".format(project))
    if os.path.isfile(path):
        return
    name = pdata.get("name") or project
    stub = (
        "# {name} — Long-Term Memory\n\n"
        "*Compiled: {date} | Source: {project}/PROJECT.yaml (auto-stub)*\n\n"
        "---\n\n"
        "## Status\n\n"
        "Auto-generated stub. Populate after first synthesis run.\n"
    ).format(name=name, date=_ts()[:10], project=project)
    try:
        os.makedirs(LONGTERM_DIR, exist_ok=True)
        atomic_write_text(path, stub)
        log("memory stub written: {0}".format(path))
        counters["memory"] += 1
    except OSError as exc:
        log("failed to write memory stub {0}: {1}".format(path, exc), "ERROR")
        counters["errors"] += 1


def write_pending(pending, counters):
    payload = {
        "updated": _ts(),
        "pending": sorted(pending),
    }
    try:
        atomic_write_json(PENDING_PATH, payload)
        if pending:
            log("pending registration: {0} project(s) need manual handling".format(len(pending)))
    except OSError as exc:
        log("failed to write pending registration {0}: {1}".format(PENDING_PATH, exc), "ERROR")
        counters["errors"] += 1


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global _LOG_FH

    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    try:
        _LOG_FH = open(LOG_PATH, "a")
    except OSError as exc:
        sys.stderr.write("cannot open log {0}: {1}\n".format(LOG_PATH, exc))
        _LOG_FH = None

    log("=== sync_workspace start ===")

    for d in (WORKSPACE_DIR, DATA_DIR, AGENTS_DIR, LONGTERM_DIR):
        os.makedirs(d, exist_ok=True)

    counters = {
        "symlinks": 0,
        "data_dirs": 0,
        "agents": 0,
        "manifest": 0,
        "memory": 0,
        "errors": 0,
    }
    pending = []

    if not os.path.isdir(PROJECTS_DIR):
        log("projects dir missing: {0}".format(PROJECTS_DIR), "ERROR")
        log("=== sync_workspace end ===")
        return 1

    for project in sorted(os.listdir(PROJECTS_DIR)):
        if project.startswith("."):
            continue  # skip dotfiles/dotdirs (.git, .claude, ...)
        if project in EXCLUDED:
            continue
        project_root = os.path.join(PROJECTS_DIR, project)
        if not os.path.isdir(project_root):
            continue  # skip stray files

        try:
            # Step 2: workspace symlink (always, for any included project dir).
            ensure_symlink(project, project_root, counters)

            pdata = load_project_yaml(project_root)
            if pdata is None:
                # Step 7: no PROJECT.yaml -> pending.
                pending.append(project)
                log("no PROJECT.yaml: {0} -> pending".format(project), "WARN")
                continue

            records = extract_agents(pdata)
            domain = pdata.get("data_domain")

            # Step 3: data dir.
            ensure_data_dir(domain, counters)

            # Steps 4 + prep for manifest: write agent yamls, enrich records.
            manifest_records = []
            for rec in records:
                rec["project_dir"] = project
                rec["soul_abs"] = abs_from_root(project_root, rec.get("soul"))
                rec["memory_abs"] = abs_from_root(project_root, rec.get("memory"))
                write_agent_yaml(rec, project, project_root, counters)
                if rec.get("agent_id"):
                    manifest_records.append(rec)

            # Step 5: manifest patch (also adds the project-level data_domain).
            if domain:
                # Carry domain so patch_manifest registers it even for stubs.
                manifest_records_for_domain = manifest_records or [{"data_domain": domain}]
            else:
                manifest_records_for_domain = manifest_records
            patch_manifest(manifest_records_for_domain, counters)

            # Step 6: long-term memory stub.
            ensure_memory_stub(project, pdata, counters)

        except Exception as exc:  # never let one project abort the run
            log("unexpected error processing {0}: {1}".format(project, exc), "ERROR")
            counters["errors"] += 1

    # Step 7 output (always write, even when empty, to clear stale entries).
    write_pending(pending, counters)

    log(
        "SUMMARY: {symlinks} symlinks created, {data_dirs} data dirs created, "
        "{agents} agents registered, {manifest} manifest entries added, "
        "{memory} memory stubs, {pending} pending, {errors} errors".format(
            pending=len(pending), **counters
        )
    )
    log("=== sync_workspace end ===")

    if _LOG_FH is not None:
        _LOG_FH.close()

    return 1 if counters["errors"] else 0


if __name__ == "__main__":
    # single-instance guard: cron and Vera triggers must not overlap
    import fcntl
    from pathlib import Path as _Path
    _lock_dir = _Path("/opt/data/agentic-os-root/system/locks")
    _lock_dir.mkdir(parents=True, exist_ok=True)
    _lock_fh = open(_lock_dir / "sync_workspace.lock", "w")
    try:
        fcntl.flock(_lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("[sync_workspace] another instance is running — skipping this run")
        sys.exit(0)
    sys.exit(main())
