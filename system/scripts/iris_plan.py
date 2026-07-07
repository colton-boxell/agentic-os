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
