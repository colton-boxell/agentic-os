#!/usr/bin/env python3
"""Iris — planning & decomposition agent worker.

Reads GOALS.md + current TODO.md + filesystem, audits the gap to autonomy,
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


def restore_locked(text, blocks):
    dropped = []
    for i, block in enumerate(blocks):
        sentinel = "<<<HUMAN_LOCKED_BLOCK_{0}>>>".format(i)
        if sentinel in text:
            text = text.replace(sentinel, block)
        else:
            dropped.append(block)
    if dropped:
        text = text.rstrip() + "\n\n## Human-locked (restored)\n\n" + "\n\n".join(dropped) + "\n"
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
        + "PORTFOLIO GOALS (from GOALS.md):\n{0}\n\n".format(goals_text.strip() or "(undefined)")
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
    return proc.stdout.strip()


def git_snapshot(os_root, rel_path, label):
    r = subprocess.run(["git", "-C", os_root, "add", rel_path],
                       check=False, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git add failed for {0}: {1}".format(
            rel_path, r.stderr.decode(errors="ignore")[-300:]))
    subprocess.run(
        ["git", "-C", os_root, "commit", "-q", "-m",
         "iris: snapshot {0} before rewrite".format(label), "--only", rel_path],
        check=False, capture_output=True)


def write_todo(os_root, rel_path, content, label):
    target = Path(os_root) / rel_path
    if target.exists():
        git_snapshot(os_root, rel_path, label)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content if content.endswith("\n") else content + "\n")
