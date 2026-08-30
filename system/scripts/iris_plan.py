#!/usr/bin/env python3
"""Iris — planning & decomposition agent worker.

Reads GOAL.md + current TODO.md + filesystem, audits the gap to autonomy,
and writes an implementation-path TODO at global and per-project altitudes.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

OUTPUT_FRESH_DAYS = 7


def load_manifest(os_root):
    p = Path(os_root) / "system" / "manifest.json"
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def _log_recent_success(log_path):
    p = Path(log_path)
    if not p.exists():
        return False
    try:
        lines = [l for l in p.read_text(errors="ignore").splitlines() if l.strip()]
    except Exception:
        return False
    if not lines:
        return False
    tail = "\n".join(lines[-15:]).lower()
    if "success" in tail and "fail" not in lines[-1].lower() and "error" not in lines[-1].lower():
        return True
    return "fail" not in tail and "error" not in tail and "traceback" not in tail


def audit_project(os_root, project, manifest):
    root = Path(os_root)
    proj_dir = root / "workspace" / project
    result = {
        "project": project,
        "project_yaml": (proj_dir / "PROJECT.yaml").exists(),
        "goals_present": (proj_dir / "GOALS.md").exists()
        and (proj_dir / "GOALS.md").read_text(errors="ignore").strip() != "",
        "todo_present": (proj_dir / "TODO.md").exists(),
        "agents": {},
    }
    for agent_id, cfg in manifest.get("agents", {}).items():
        if cfg.get("project") != project:
            continue
        auto = cfg.get("automation") or {}
        script = auto.get("script") or cfg.get("script")
        schedule = auto.get("schedule") or cfg.get("schedule")
        out_dir = cfg.get("output_dir")
        log_path = cfg.get("log") or (auto.get("log") if isinstance(auto, dict) else None)
        soul = cfg.get("soul")
        memory = cfg.get("memory")
        result["agents"][agent_id] = {
            "script_path": script,
            "script_executable": bool(script) and os.access(script, os.X_OK),
            "scheduled": bool(schedule),
            "output_dir": out_dir,
            "output_fresh": _output_fresh(out_dir),
            "log_recent_success": _log_recent_success(log_path) if log_path else False,
            "soul_present": bool(soul) and Path(soul).exists(),
            "memory_present": bool(memory) and Path(memory).exists(),
        }
    return result


def _output_fresh(out_dir):
    if not out_dir:
        return False
    p = Path(out_dir)
    if not p.is_dir():
        return False
    entries = [e for e in p.iterdir() if e.name != ".gitkeep"]
    if not entries:
        return False
    newest = max(e.stat().st_mtime for e in entries)
    return (time.time() - newest) < OUTPUT_FRESH_DAYS * 86400


LOCKED_RE = re.compile(
    r"<!--\s*human-locked\s*-->.*?<!--\s*/human-locked\s*-->", re.DOTALL)


def global_is_stale(os_root, manifest, force):
    """Global reconciles only when portfolio state changed: force, root GOAL.md
    newer than docs/TODO.md, or any project TODO newer than docs/TODO.md."""
    if force:
        return True
    root = Path(os_root)
    todo = root / "docs" / "TODO.md"
    if not todo.exists():
        return True
    todo_mtime = todo.stat().st_mtime
    goals = root / "GOAL.md"
    if goals.exists() and goals.stat().st_mtime >= todo_mtime:
        return True
    for proj in discover_projects(os_root):
        ptodo = root / "workspace" / proj / "TODO.md"
        if ptodo.exists() and ptodo.stat().st_mtime > todo_mtime:
            return True
    return False


def layer_is_stale(goals_path, todo_path, structural_changed):
    if structural_changed:
        return True
    todo = Path(todo_path)
    if not todo.exists():
        return True
    goals = Path(goals_path)
    if not goals.exists():
        return False  # no goal -> caller flags "undefined", not a rewrite
    return goals.stat().st_mtime >= todo.stat().st_mtime


def extract_locked(text):
    blocks = []

    def _sub(m):
        idx = len(blocks)
        blocks.append(m.group(0))
        return "<<<HUMAN_LOCKED_BLOCK_{0}>>>".format(idx)

    stripped = LOCKED_RE.sub(_sub, text)
    return stripped, blocks


_ORPHAN_SENTINEL_RE = re.compile(r"^<<<HUMAN_LOCKED_BLOCK_\d+>>>\n?", re.MULTILINE)


def restore_locked(text, blocks):
    dropped = []
    for i, block in enumerate(blocks):
        sentinel = "<<<HUMAN_LOCKED_BLOCK_{0}>>>".format(i)
        if sentinel in text:
            text = text.replace(sentinel, block, 1)
            text = text.replace(sentinel, "")   # strip stray duplicate sentinels
        else:
            dropped.append(block)
    if dropped:
        text = text.rstrip() + "\n\n## Human-locked (restored)\n\n" + "\n\n".join(dropped) + "\n"
    # The model sometimes hallucinates sentinel-shaped lines with no matching
    # real block (e.g. when the source doc had none to begin with) — those
    # have no content to restore, so strip them rather than leak them into
    # the published doc.
    text = _ORPHAN_SENTINEL_RE.sub("", text)
    return text


_RULES_BLOCK = """RULES:
- Output ONLY the TODO.md markdown. No preamble, no code fences.
- Keep any line matching <<<HUMAN_LOCKED_BLOCK_N>>> EXACTLY as-is, on its own line.
- Base every checklist item on the FACTS given. Do not invent files or state.
- Sections in order: Goal, Autonomy checklist (each item ✓ or ✗ with the fact),
  Next actions (ordered path to end-to-end autonomy), Blockers.
"""


def build_project_prompt(project, goal_text, todo_stripped, audit):
    facts = json.dumps(audit, indent=2)
    return (
        "You are Iris, a terse systems-planning analyst. Write the TODO.md for "
        "project '{0}'.\n\n".format(project)
        + "GOAL (from GOALS.md):\n{0}\n\n".format(goal_text.strip() or "(undefined)")
        + "VERIFIED FILESYSTEM FACTS (the autonomy audit):\n{0}\n\n".format(facts)
        + "CURRENT TODO (for continuity; may contain locked-block sentinels):\n"
        + "{0}\n\n".format(todo_stripped.strip() or "(none)")
        + "'Done' for this project = pipeline runs end-to-end on its own: script "
        "executable, agent registered, schedule present (or intentionally null), "
        "output produced on a fresh cadence, logs clean.\n\n"
        + _RULES_BLOCK
    )


def build_global_prompt(goals_text, todo_stripped, stream_rollup):
    return (
        "You are Iris, a terse systems-planning analyst. Write the GLOBAL "
        "portfolio docs/TODO.md.\n\n"
        + "PORTFOLIO GOALS (from GOAL.md):\n{0}\n\n".format(goals_text.strip() or "(undefined)")
        + "PER-STREAM STATUS (verified filesystem roll-up):\n{0}\n\n".format(stream_rollup)
        + "CURRENT TODO (preserve locked-block sentinels verbatim):\n{0}\n\n".format(
            todo_stripped.strip() or "(none)")
        + "'Done' at portfolio level = each stream both produces AND measures "
        "revenue autonomously.\n\n"
        + _RULES_BLOCK
    )


def call_hermes(prompt, model):
    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    env = {**os.environ, "HERMES_HOME": os.environ.get("HERMES_HOME", "/opt/data")}
    proc = subprocess.run(
        [hermes_bin, "-m", model, "-z", prompt],
        env=env, capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError("hermes failed ({0}): {1}".format(proc.returncode, proc.stderr[-500:]))
    out = proc.stdout.strip()
    # Hermes reports exhausted retries/provider failures as a normal exit-0
    # final_response (e.g. "API call failed after 3 retries: ..."), not a
    # nonzero exit — so a clean exit code alone doesn't mean real content.
    # Our own prompt rules require markdown output starting with a heading;
    # anything else is a swallowed failure and must not overwrite a TODO.md.
    if not out.startswith("#"):
        raise RuntimeError("hermes returned non-markdown output (likely a swallowed "
                            "failure, not a real TODO): {0}".format(out[:300]))
    return out


def git_snapshot(os_root, rel_path, label):
    r = subprocess.run(["git", "-C", os_root, "add", rel_path],
                       check=False, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git add failed for {0}: {1}".format(
            rel_path, r.stderr.decode(errors="ignore")[-300:]))
    # Nothing staged for this path -> nothing to snapshot (clean no-op).
    staged = subprocess.run(
        ["git", "-C", os_root, "diff", "--cached", "--quiet", "--", rel_path],
        check=False)
    if staged.returncode == 0:
        return
    c = subprocess.run(
        ["git", "-C", os_root, "commit", "-q", "-m",
         "iris: snapshot {0} before rewrite".format(label), "--only", rel_path],
        check=False, capture_output=True)
    if c.returncode != 0:
        raise RuntimeError("git commit (snapshot) failed for {0}: {1}".format(
            rel_path, c.stderr.decode(errors="ignore")[-300:]))


def write_todo(os_root, rel_path, content, label):
    target = Path(os_root) / rel_path
    if target.exists():
        git_snapshot(os_root, rel_path, label)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content if content.endswith("\n") else content + "\n")


EXCLUDED = {"scripts", "graphify-out", "curiosity_physics",
            "fractal-reflectarray-explorer", "accounting_and_forecast_logs",
            "accounting_and_forecast_raw"}


def discover_projects(os_root):
    ws = Path(os_root) / "workspace"
    out = []
    if not ws.is_dir():
        return out
    for d in ws.iterdir():
        if d.is_dir() and d.name not in EXCLUDED and (d / "PROJECT.yaml").exists():
            out.append(d.name)
    return out


def roll_up_streams(os_root, manifest):
    lines = []
    for proj in sorted(discover_projects(os_root)):
        a = audit_project(os_root, proj, manifest)
        wired = sum(1 for ag in a["agents"].values() if ag["script_executable"])
        fresh = any(ag["output_fresh"] for ag in a["agents"].values())
        lines.append(
            "- {0}: {1} agent(s), {2} wired, output_fresh={3}, goals={4}".format(
                proj, len(a["agents"]), wired, fresh, a["goals_present"]))
    return "\n".join(lines) if lines else "(no projects)"


def plan_project(os_root, project, manifest, model, dry_run, force):
    proj_dir = Path(os_root) / "workspace" / project
    goals_path = proj_dir / "GOALS.md"
    todo_path = proj_dir / "TODO.md"
    if not goals_path.exists() or goals_path.read_text(errors="ignore").strip() == "":
        msg = ("# TODO — {0}\n\n> ⚠ goal undefined: create "
               "workspace/{0}/GOALS.md. Iris will not invent one.\n".format(project))
        if dry_run:
            print(msg)
            return "undefined"
        write_todo(os_root, "workspace/{0}/TODO.md".format(project), msg, project)
        return "undefined"
    if not force and not layer_is_stale(str(goals_path), str(todo_path), False):
        return "skip"
    audit = audit_project(os_root, project, manifest)
    old_todo = todo_path.read_text(errors="ignore") if todo_path.exists() else ""
    stripped, blocks = extract_locked(old_todo)
    prompt = build_project_prompt(project, goals_path.read_text(errors="ignore"),
                                  stripped, audit)
    generated = call_hermes(prompt, model)
    final = restore_locked(generated, blocks)
    if dry_run:
        print(final)
        return "dry"
    write_todo(os_root, "workspace/{0}/TODO.md".format(project), final, project)
    return "written"


def plan_global(os_root, manifest, model, dry_run, force):
    goals_path = Path(os_root) / "GOAL.md"
    todo_path = Path(os_root) / "docs" / "TODO.md"
    if not goals_path.exists() or goals_path.read_text(errors="ignore").strip() == "":
        return "undefined"
    # Global reconciles only when portfolio state changed (see global_is_stale).
    if not global_is_stale(os_root, manifest, force):
        return "skip"
    old_todo = todo_path.read_text(errors="ignore") if todo_path.exists() else ""
    stripped, blocks = extract_locked(old_todo)
    prompt = build_global_prompt(goals_path.read_text(errors="ignore"),
                                 stripped, roll_up_streams(os_root, manifest))
    generated = call_hermes(prompt, model)
    final = restore_locked(generated, blocks)
    if dry_run:
        print(final)
        return "dry"
    write_todo(os_root, "docs/TODO.md", final, "global")
    return "written"


def _stamp_state(os_root, key):
    p = Path(os_root) / "system" / "vera" / "state.json"
    try:
        state = json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        state = {}
    state[key] = time.time()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(p)


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="iris_plan")
    ap.add_argument("project", nargs="?", default=None)
    ap.add_argument("--global", dest="glob", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry-run", dest="dry_run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ns = ap.parse_args(argv)
    if not ns.glob and not ns.all and ns.project is None:
        ns.all = True  # zero-arg == --all (Vera calls with no args)
    return ns


def main(argv):
    ns = parse_args(argv)
    os_root = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
    model = os.environ.get("IRIS_MODEL", "os-standard")
    manifest = load_manifest(os_root)
    results = []
    try:
        if ns.glob or ns.all:
            results.append(("global", plan_global(os_root, manifest, model,
                                                   ns.dry_run, ns.force)))
        if ns.all:
            for proj in discover_projects(os_root):
                results.append((proj, plan_project(os_root, proj, manifest, model,
                                                    ns.dry_run, ns.force)))
        elif ns.project:
            results.append((ns.project, plan_project(os_root, ns.project, manifest,
                                                      model, ns.dry_run, ns.force)))
        for name, r in results:
            print("iris: {0} -> {1}".format(name, r))
        if not ns.dry_run and results:
            _stamp_state(os_root, "iris_last_plan")
        return 0
    except Exception as e:
        print("iris: ERROR {0}".format(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
