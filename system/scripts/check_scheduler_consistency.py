#!/usr/bin/env python3
"""check_scheduler_consistency.py — manifest vs crontab vs disk drift detector.

Compares:
  1. manifest.scheduler.jobs (id, schedule, script) against installed crontab lines
  2. crontab entries against the manifest (unregistered jobs)
  3. every referenced script path against disk (exists + executable)
  4. each agent automation block against its scheduler job (schedule agreement)

Exit 0 when clean; exit 1 with a line-per-issue report on drift. Designed to be
run nightly from pipeline_status.sh so drift lands in the Telegram summary.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
MANIFEST = OS_ROOT / "system" / "manifest.json"

CRON_LINE = re.compile(
    r"^(?P<schedule>(?:[\d*/,-]+\s+){4}[\d*/,-]+)\s+(?P<command>.+)$"
)


def normalize_schedule(s: str) -> str:
    return " ".join(s.split())


def read_crontab() -> list[tuple[str, str]]:
    """Return [(schedule, command), ...] from root's crontab."""
    out = subprocess.run(
        ["crontab", "-l"], capture_output=True, text=True, check=False
    )
    if out.returncode != 0:
        return []
    entries = []
    for line in out.stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" in line.split()[0]:
            continue
        m = CRON_LINE.match(line)
        if m:
            entries.append(
                (normalize_schedule(m.group("schedule")), m.group("command"))
            )
    return entries


def script_from_command(command: str) -> str | None:
    """Pick the script path out of a cron command line."""
    for token in command.split():
        if token.startswith("/") and (
            token.endswith(".sh") or token.endswith(".py")
        ):
            return token
    return None


def main() -> int:
    issues: list[str] = []

    try:
        manifest = json.loads(MANIFEST.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"DRIFT: manifest unreadable: {exc}")
        return 1

    jobs = manifest.get("scheduler", {}).get("jobs", [])
    agents = manifest.get("agents", {})
    cron = read_crontab()
    cron_by_script: dict[str, list[str]] = {}
    for schedule, command in cron:
        script = script_from_command(command)
        if script:
            cron_by_script.setdefault(script, []).append(schedule)

    # 1. every manifest job must exist in cron with a matching schedule
    for job in jobs:
        jid = job.get("id", "?")
        script = job.get("script")
        schedule = normalize_schedule(job.get("schedule", ""))
        if not script:
            issues.append(f"manifest job '{jid}' has no script field")
            continue
        cron_schedules = cron_by_script.get(script, [])
        if not cron_schedules:
            issues.append(f"manifest job '{jid}' ({script}) not installed in crontab")
        elif schedule not in cron_schedules:
            issues.append(
                f"manifest job '{jid}' schedule '{schedule}' != crontab {cron_schedules}"
            )

    # 2. every cron entry must be registered in the manifest
    manifest_scripts = {j.get("script") for j in jobs if j.get("script")}
    for script, schedules in cron_by_script.items():
        if script not in manifest_scripts:
            issues.append(
                f"crontab runs unregistered script {script} ({', '.join(schedules)})"
            )

    # 3. all referenced scripts must exist and be executable
    for script in sorted(manifest_scripts | set(cron_by_script)):
        p = Path(script)
        if not p.exists():
            issues.append(f"script missing on disk: {script}")
        elif not os.access(p, os.X_OK):
            issues.append(f"script not executable: {script}")

    # 4. agent automation blocks must agree with their scheduler job
    jobs_by_script = {j["script"]: j for j in jobs if j.get("script")}
    for agent_id, agent in agents.items():
        auto = agent.get("automation")
        if not auto or not auto.get("script"):
            continue
        # schedule explicitly null means intentionally unscheduled — skip scheduler checks
        if "schedule" in auto and auto["schedule"] is None:
            continue
        job = jobs_by_script.get(auto["script"])
        if job is None:
            issues.append(
                f"agent {agent_id} automation script {auto['script']} has no scheduler job"
            )
            continue
        a_sched = normalize_schedule(auto.get("schedule", ""))
        j_sched = normalize_schedule(job.get("schedule", ""))
        # vera documents both of its schedules in one automation string — skip composites
        if "+" in a_sched:
            continue
        if a_sched != j_sched:
            issues.append(
                f"agent {agent_id} automation schedule '{a_sched}' != job '{job['id']}' '{j_sched}'"
            )

    if issues:
        for issue in issues:
            print(f"DRIFT: {issue}")
        return 1
    print("scheduler consistency: OK "
          f"({len(jobs)} manifest jobs, {len(cron)} cron entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
