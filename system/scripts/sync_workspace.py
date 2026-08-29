#!/usr/bin/env python3
"""
sync_workspace.py — nightly sync of workspace/ projects into the agentic OS root.

Projects now live as real directories under WORKSPACE ($OS_ROOT/workspace); they are
no longer symlinks. For each project directory under WORKSPACE (minus non-project
entries) this script:
  1. Creates the data domain directory (if PROJECT.yaml declares data_domain).
  2. Writes/updates agents/<agent_id>.yaml for each agent in PROJECT.yaml.
  3. Patches manifest.json with agent + data_domain entries (additive, never clobber).
  4. Writes a memory stub under memory/agents/ if none exists.
  5. Logs projects with no PROJECT.yaml to system/pending_registration.json.
  6. Logs everything with timestamps.

Idempotent and safe to run repeatedly. Exits 0 on success, 1 if any error occurred
(processing of remaining projects continues regardless).
"""

import json
import os
import sys
import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML is required (pip install pyyaml)\n")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")

# Canonical stream taxonomy lives in ledger.py — import it rather than
# duplicating the list here. Path-safe: insert its directory temporarily,
# never leave it polluting sys.path. Missing/broken import degrades to
# "skip validation" (never crashes the sync — same philosophy as everywhere
# else in this file).
_LEDGER_DIR = os.path.join(ROOT, "workspace", "platform_accounting", "scripts")
sys.path.insert(0, _LEDGER_DIR)
try:
    from ledger import STREAMS
except ImportError:
    STREAMS = None
finally:
    sys.path.remove(_LEDGER_DIR)
WORKSPACE = os.path.join(ROOT, "workspace")
DATA_DIR = os.path.join(ROOT, "data")
AGENTS_DIR = os.path.join(ROOT, "department")
MANIFEST_PATH = os.path.join(ROOT, "system", "manifest.json")
MEMORY_AGENTS_DIR = os.path.join(ROOT, "memory", "agents")
LOG_PATH = os.path.join(ROOT, "system", "logs", "sync_workspace.log")
PENDING_PATH = os.path.join(ROOT, "system", "pending_registration.json")
GAPS_PATH = os.path.join(ROOT, "system", "logs", "architecture_gaps.jsonl")

# Non-project entries that live inside workspace/ but must not be registered as agents.
EXCLUDED = {
    "scripts",
    "system",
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
            # Org-chart fields (plus the revenue-stream tag, see ledger.py
            # STREAMS) are project-level metadata; merge down like
            # data_domain/name.
            for key in ("category", "division", "reports_to", "stream"):
                if pdata.get(key) is not None:
                    rec.setdefault(key, pdata[key])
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
def normalize_data_domain(domain):
    """Strip a leading 'data/' — PROJECT.yaml's data_domain is already DATA_DIR-relative."""
    if domain and (domain == "data" or domain.startswith("data/")):
        domain = domain[len("data/"):] if domain != "data" else ""
    return domain


def ensure_data_dir(domain, counters):
    domain = normalize_data_domain(domain)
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


def validate_stream(value, agent_id):
    """Warn (never crash) when a resolved stream value isn't in ledger.py's
    STREAMS enum. Legacy/malformed agents must never crash the sync."""
    if STREAMS is not None and value not in STREAMS:
        log("agent {0}: stream '{1}' not in ledger.py STREAMS {2}".format(
            agent_id, value, STREAMS), "WARN")
    return value


def build_agent_yaml(rec, project, project_root):
    agent_id = rec["agent_id"]
    domain = normalize_data_domain(rec.get("data_domain"))
    soul = abs_from_root(project_root, rec.get("soul"))
    # memory/learnings live in the single consolidated store, not the project tree
    memory = os.path.join(MEMORY_AGENTS_DIR, "{0}.md".format(agent_id))
    learnings = os.path.join(MEMORY_AGENTS_DIR, "{0}.learnings.md".format(agent_id))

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
        "stream": validate_stream(rec.get("stream") or "platform", agent_id),
    }
    if rec.get("tools"):
        doc["tools"] = rec["tools"]
    return doc


def write_agent_yaml(rec, project, project_root, counters):
    agent_id = rec.get("agent_id")
    if not agent_id:
        return  # workspace-only stub
    if rec.get("status") in ("deprecated", "retired"):
        return  # archived under archive/agents/ — do not regenerate
    doc = build_agent_yaml(rec, project, project_root)
    # Filename: agent_id with dots -> underscores, matching storefront_scout.yaml.
    fname = agent_id.replace(".", "_") + ".yaml"
    dept_dir = os.path.join(AGENTS_DIR, rec.get("division") or "unassigned")
    path = os.path.join(dept_dir, fname)
    text = yaml.safe_dump(doc, default_flow_style=False, sort_keys=False)
    try:
        os.makedirs(dept_dir, exist_ok=True)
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


def apply_org_fields(entry, rec):
    """
    Set the five frozen org-chart fields (plus the revenue-stream tag) on a
    manifest agent entry from a PROJECT.yaml record, returning True if
    anything changed.

    Passthrough only: PROJECT.yaml values win when present; category and
    reports_to default (home / board), and stream defaults to "platform",
    when neither the record nor the existing entry supplies them, so legacy
    agents that predate the schema never crash. No other field on the entry
    is touched.
    """
    changed = False

    def _set(key, value):
        nonlocal changed
        if value is not None and entry.get(key) != value:
            entry[key] = value
            changed = True

    _set("category", rec.get("category") or entry.get("category") or "home")
    _set("division", rec.get("division"))
    _set("reports_to", rec.get("reports_to") or entry.get("reports_to") or "board")
    _set("persona", rec.get("persona"))
    _set("invoke", rec.get("invoke"))
    _set("stream", validate_stream(
        rec.get("stream") or entry.get("stream") or "platform", rec.get("agent_id")))
    return changed


def patch_manifest(records, counters):
    """Additively patch manifest.json with new agents and data_domains."""
    new_agents = [r for r in records if r.get("agent_id")]
    new_domains = {normalize_data_domain(r["data_domain"]) for r in records if r.get("data_domain")}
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
            # Existing agent: passthrough of org-chart fields only. Every other
            # field (authority, boundaries, automation, data_reads, ...) is left
            # exactly as it is — this preserves the additive, never-clobber
            # contract for symlinks, data dirs, agent configs, and memory stubs.
            if apply_org_fields(manifest["agents"][agent_id], rec):
                log("manifest: updated org fields for {0}".format(agent_id))
                counters["manifest"] += 1
                changed = True
            continue
        entry = {
            "name": rec.get("name") or agent_id,
            "project": rec.get("project_dir"),
            "soul": rec.get("soul_abs"),
            "memory": rec.get("memory_abs"),
            "capabilities": rec.get("capabilities") or [],
            "status": "active",
        }
        # Org-chart fields (frozen schema). Missing values default so legacy
        # projects that predate the schema never crash and land in a sane spot.
        apply_org_fields(entry, rec)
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
    path = os.path.join(MEMORY_AGENTS_DIR, "{0}.md".format(project))
    if os.path.isfile(path):
        return
    name = pdata.get("name") or project
    stub = (
        "# {name} — Consolidated Memory\n\n"
        "*Compiled: {date} | Source: {project}/PROJECT.yaml (auto-stub)*\n\n"
        "---\n\n"
        "## Status\n\n"
        "Auto-generated stub. Populate after first synthesis run.\n"
    ).format(name=name, date=_ts()[:10], project=project)
    try:
        os.makedirs(MEMORY_AGENTS_DIR, exist_ok=True)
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


def set_tenet_status(agent_ids, has_gaps, manifest_path=MANIFEST_PATH):
    """Set tenet_status on each agent's manifest entry. Additive, matches
    the never-clobber contract of patch_manifest — only this one field."""
    manifest_path = str(manifest_path)  # Ensure it's a string, not Path
    try:
        with open(manifest_path) as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        return
    status = "gaps_open" if has_gaps else "clean"
    changed = False
    for agent_id in agent_ids:
        entry = manifest.get("agents", {}).get(agent_id)
        if entry is None:
            continue
        if entry.get("tenet_status") != status:
            entry["tenet_status"] = status
            changed = True
    if changed:
        atomic_write_json(manifest_path, manifest)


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

    for d in (WORKSPACE, DATA_DIR, AGENTS_DIR, MEMORY_AGENTS_DIR):
        os.makedirs(d, exist_ok=True)

    counters = {
        "data_dirs": 0,
        "agents": 0,
        "manifest": 0,
        "memory": 0,
        "errors": 0,
    }
    pending = []

    if not os.path.isdir(WORKSPACE):
        log("workspace dir missing: {0}".format(WORKSPACE), "ERROR")
        log("=== sync_workspace end ===")
        return 1

    for project in sorted(os.listdir(WORKSPACE)):
        if project.startswith("."):
            continue  # skip dotfiles/dotdirs (.git, .claude, ...)
        if project in EXCLUDED:
            continue  # skip non-project entries (scripts, system)
        project_root = os.path.join(WORKSPACE, project)
        if not os.path.isdir(project_root):
            continue  # skip stray files

        try:
            # workspace/<project> is now a real directory (no symlink step).
            pdata = load_project_yaml(project_root)
            if pdata is None:
                # no PROJECT.yaml -> pending.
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
                # consolidated memory store, keyed by agent_id (not project path)
                rec["memory_abs"] = os.path.join(
                    MEMORY_AGENTS_DIR, "{0}.md".format(rec["agent_id"])) if rec.get("agent_id") else None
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

            # Architecture tenet audit — flags, never blocks (spec 2026-08-14).
            try:
                import architecture_audit
                # audit_project reads authority/capabilities from the manifest
                # we just patched above, so re-read it fresh rather than pass
                # the pre-patch dict.
                with open(MANIFEST_PATH) as fh:
                    fresh_manifest = json.load(fh)
                gaps = architecture_audit.audit_project(
                    project, workspace_dir=Path(WORKSPACE), manifest=fresh_manifest)
                architecture_audit.write_gaps(project, gaps, Path(GAPS_PATH), reconcile=True)
                if gaps:
                    log("architecture audit: {0} gap(s) flagged for {1}".format(len(gaps), project))
                agent_ids = [r["agent_id"] for r in manifest_records if r.get("agent_id")]
                set_tenet_status(agent_ids, has_gaps=bool(gaps))
            except Exception as exc:
                log("architecture audit failed for {0}: {1}".format(project, exc), "WARN")

        except Exception as exc:  # never let one project abort the run
            log("unexpected error processing {0}: {1}".format(project, exc), "ERROR")
            counters["errors"] += 1

    # Step 7 output (always write, even when empty, to clear stale entries).
    write_pending(pending, counters)

    log(
        "SUMMARY: {data_dirs} data dirs created, "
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
