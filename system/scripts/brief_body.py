#!/usr/bin/env python3
"""brief_body.py — deterministic daily brief body (Chinook path + job/infra health).

Replaces the three separate messages formerly sent by daily_brief.sh,
pipeline_status.sh, and system_health_report.sh. No LLM call: every section is
built from source files or live probes and printed verbatim, so the message
can never drift into "all green" while a job is actually broken.

Usage:   python3 brief_body.py [--date YYYY-MM-DD]
Testing: python3 brief_body.py --demo
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import check_scheduler_consistency as scc  # noqa: E402

TZ = ZoneInfo("America/Edmonton")
OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
WORKSPACE = OS_ROOT / "workspace"
LOGS_DIR = OS_ROOT / "system" / "logs"

FAIL_PATTERNS = ("Traceback", "ERROR", "CRITICAL", "ABORT")

# Per-job override of the log path derived from the crontab's ">>" redirect,
# for the rare case where a job's cron redirect doesn't match what it
# actually writes to. Empty by default — confirmed 2026-09-07 that
# chinook_daily.sh's redirect (engineering.chinook_editor.log) *is* the log
# it writes to (fresh same-day entries present); a prior override pointing
# this check at the long-abandoned chinook_daily.log caused a permanent
# false "stale, last run Nh ago" flag. Don't re-add without confirming
# which log is actually live.
LOG_OVERRIDES: dict[str, Path] = {}

# schedule prefix -> max allowed log age in hours. Sub-hourly (*/N) jobs are
# skipped entirely — they're silent watchdogs, mtime tells us nothing about
# health; daemon liveness is covered by the direct probes below instead.
DAILY_MAX_AGE_H = 26
WEEKLY_MAX_AGE_H = 24 * 8
MONTHLY_MAX_AGE_H = 24 * 32
HOURLY_MAX_AGE_H = 1.5


def schedule_kind(schedule: str) -> tuple[str, float] | None:
    """Classify a 5-field cron schedule. Returns (kind, max_age_hours) or None to skip."""
    minute, hour, dom, month, dow = schedule.split()
    if "*/" in minute or "*/" in hour:
        return None  # sub-hourly/hourly watchdog — mtime not meaningful when healthy
    if dom == "*" and month == "*" and dow == "*":
        if hour == "*":
            return ("hourly", HOURLY_MAX_AGE_H)
        return ("daily", DAILY_MAX_AGE_H)
    if dom == "*" and month == "*" and dow != "*":
        return ("weekly", WEEKLY_MAX_AGE_H)
    if dom != "*" and month == "*":
        return ("monthly", MONTHLY_MAX_AGE_H)
    return ("daily", DAILY_MAX_AGE_H)


def log_path_from_command(command: str) -> Path | None:
    m = re.search(r">>\s*(\S+\.log)", command)
    return Path(m.group(1)) if m else None


def job_name_from_command(command: str) -> str:
    script = scc.script_from_command(command) or command
    return Path(script).stem


JOB_LOG_OFFSETS_PATH = OS_ROOT / "data" / "system" / "daily_brief" / "job_log_offsets.json"


def _load_job_log_offsets() -> dict:
    if not JOB_LOG_OFFSETS_PATH.exists():
        return {}
    try:
        return json.loads(JOB_LOG_OFFSETS_PATH.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def _save_job_log_offsets(offsets: dict) -> None:
    JOB_LOG_OFFSETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    JOB_LOG_OFFSETS_PATH.write_text(json.dumps(offsets, indent=2, sort_keys=True) + "\n")


def check_jobs(now: float) -> tuple[list[str], int, int]:
    """Return (problem_lines, ok_count, checked_count)."""
    problems: list[str] = []
    ok = 0
    checked = 0
    offsets = _load_job_log_offsets()
    for schedule, command in scc.read_crontab():
        logfile = log_path_from_command(command)
        if logfile is None:
            continue
        name = job_name_from_command(command)
        logfile = LOG_OVERRIDES.get(name, logfile)
        kind = schedule_kind(schedule)
        checked += 1

        if not logfile.exists():
            problems.append(f"{name} — no log file yet")
            continue

        if kind is not None:
            _, max_age_h = kind
            age_h = (now - logfile.stat().st_mtime) / 3600
            if age_h > max_age_h:
                problems.append(f"{name} — stale, last run {age_h:.0f}h ago")
                continue

        # Scan only the lines appended since the last brief run for a
        # failure signal — this is what catches a job that ran on time and
        # crashed. A fixed-size tail (confirmed 2026-09-07: last 40 lines)
        # keeps re-reporting an old, already-resolved failure for as long as
        # it stays inside that window, even after later runs succeeded.
        key = str(logfile)
        size = logfile.stat().st_size
        start = offsets.get(key, 0)
        if start > size:
            start = 0  # log rotated/truncated since last check
        try:
            with logfile.open("r", errors="replace") as f:
                f.seek(start)
                new_lines = f.read().splitlines()
        except OSError:
            new_lines = []
        offsets[key] = size

        bad_line = next(
            (l for l in new_lines if any(p in l for p in FAIL_PATTERNS)), None
        )
        if bad_line:
            problems.append(f"{name} — {bad_line.strip()[:140]}")
        else:
            ok += 1

    _save_job_log_offsets(offsets)
    return problems, ok, checked


def classify(ok: bool, degraded: bool = False) -> str:
    if not ok:
        return "\U0001f534 CRITICAL"
    if degraded:
        return "\U0001f7e1 DEGRADED"
    return "\U0001f7e2 HEALTHY"


def infra_checks() -> tuple[list[str], list[str], str]:
    """Return (summary_lines, action_items, overall_emoji)."""
    lines: list[str] = []
    actions: list[str] = []
    statuses: list[str] = []

    disk = subprocess.run(
        ["df", "/opt/data", "--output=avail,pcent", "-BM"],
        capture_output=True, text=True, check=False,
    ).stdout.strip().splitlines()
    free_mb = pct = None
    if len(disk) >= 2:
        parts = disk[1].split()
        free_mb = int(parts[0].rstrip("M"))
        pct = int(parts[1].rstrip("%"))
        disk_status = classify(free_mb > 1000, degraded=free_mb <= 5000)
        lines.append(f"Disk {free_mb} MB free ({pct}% used) — {disk_status}")
        statuses.append(disk_status)
        if free_mb < 5000:
            actions.append(f"Disk space: {free_mb} MB free — {'cleanup needed' if free_mb < 1000 else 'monitor'}")

    vec_db = OS_ROOT / "memory" / "vectors" / "index.db"
    if vec_db.exists():
        age_days = (time.time() - vec_db.stat().st_mtime) / 86400
        v_status = classify(age_days <= 14, degraded=age_days > 7)
        lines.append(f"Vector index {age_days:.0f}d old — {v_status}")
        statuses.append(v_status)
        if age_days > 7:
            actions.append(f"Vector index {age_days:.0f}d old — run ingest_vectors.py")

    env_path = Path("/opt/data/.env")
    # TELEGRAM_BOT_TOKEN deliberately excluded: it lives in
    # /opt/data/home/.claude/channels/telegram/.env instead (see the
    # dedicated tg_ok check below), not in this file — see the comment in
    # /opt/data/.env for why.
    keys = ["OPENROUTER_API_KEY", "FIRECRAWL_API_KEY"]
    missing = []
    if env_path.exists():
        content = "\n".join(
            l for l in env_path.read_text(errors="replace").splitlines()
            if not l.strip().startswith("#")
        )
        for k in keys:
            val = content.split(k + "=")[1].split("\n")[0].strip() if k in content else ""
            if len(val) <= 10:
                missing.append(k)
    else:
        missing = keys[:]
    keys_status = classify(len(missing) < len(keys), degraded=bool(missing))
    lines.append(f"API keys {'all set' if not missing else 'missing: ' + ', '.join(missing)} — {keys_status}")
    statuses.append(keys_status)
    if missing:
        actions.append(f"API keys missing: {', '.join(missing)}")

    tg_ok = True
    try:
        env_file = Path("/opt/data/home/.claude/channels/telegram/.env")
        token = ""
        for l in env_file.read_text(errors="replace").splitlines():
            if l.startswith("TELEGRAM_BOT_TOKEN"):
                token = l.split("=", 1)[1].strip()
                break
        tg_ok = bool(re.match(r"^\d+:[A-Za-z0-9_-]{30,}$", token))
    except OSError:
        tg_ok = False
    tg_status = classify(tg_ok)
    statuses.append(tg_status)
    if not tg_ok:
        actions.append("Telegram bot token missing/invalid format")

    # telegram_daemon.py was retired 2026-09-07 in favor of the telegram-ops
    # plugin running inside hermes gateway run's own native Telegram adapter
    # (see memory/project_telegram_daemon_dual_consumer.md) — check for the
    # gateway process itself, not the decommissioned daemon.
    daemon_ok = False
    try:
        ps = subprocess.run(["ps", "-eo", "pid,cmd"], capture_output=True, text=True, check=False).stdout
        daemon_ok = any(
            "hermes gateway run" in l for l in ps.splitlines()
        )
    except OSError:
        pass
    daemon_status = classify(daemon_ok)
    lines.append(f"Hermes gateway (Telegram) {'running' if daemon_ok else 'NOT running'} — {daemon_status}")
    statuses.append(daemon_status)
    if not daemon_ok:
        actions.append("hermes gateway run not running — Telegram (and every other platform) is down")

    omni_ok = False
    omni_count = "?"
    try:
        resp = subprocess.run(
            ["curl", "-s", "--max-time", "5", "http://127.0.0.1:20128/api/monitoring/health"],
            capture_output=True, text=True, check=False,
        ).stdout
        if '"status":"healthy"' in resp:
            omni_ok = True
            d = json.loads(resp)
            omni_count = d.get("providerSummary", {}).get("activeCount", "?")
    except Exception:
        pass
    omni_status = classify(omni_ok)
    lines.append(f"OmniRoute {'healthy, ' + str(omni_count) + ' providers' if omni_ok else 'unreachable/unhealthy'} — {omni_status}")
    statuses.append(omni_status)
    if not omni_ok:
        actions.append("OmniRoute proxy unreachable or unhealthy")

    bridge_ok = subprocess.run(
        ["curl", "-sf", "--max-time", "3", "http://127.0.0.1:8787/api/health"],
        capture_output=True, check=False,
    ).returncode == 0
    bridge_status = classify(bridge_ok)
    lines.append(f"Mercurial bridge :8787 {'up' if bridge_ok else 'DOWN'} — {bridge_status}")
    statuses.append(bridge_status)
    if not bridge_ok:
        actions.append("mercurial_bridge :8787 not responding — watchdog should restart within 10 min")

    vera_age_min = None
    try:
        lp = json.loads((OS_ROOT / "system" / "vera" / "state.json").read_text()).get("last_pass")
        if lp:
            vera_age_min = (time.time() - lp) / 60
    except Exception:
        pass
    vera_status = classify(vera_age_min is not None and vera_age_min <= 360, degraded=vera_age_min is not None and vera_age_min > 90)
    lines.append(f"Vera last pass {'never' if vera_age_min is None else f'{vera_age_min:.0f}m ago'} — {vera_status}")
    statuses.append(vera_status)
    if "HEALTHY" not in vera_status:
        actions.append(f"Vera last pass {'never' if vera_age_min is None else f'{vera_age_min:.0f}m ago'} — check cron / orchestrator.sh")

    ren_age_min = None
    try:
        ren_log = LOGS_DIR / "network_coordinator.log"
        with open(ren_log, "rb") as f:
            f.seek(max(0, os.path.getsize(ren_log) - 65536))
            for line in f.read().decode(errors="replace").splitlines():
                if "Heartbeat:" in line and line.startswith("["):
                    ts = datetime.strptime(line[1:line.index("]")].replace("T", " "), "%Y-%m-%d %H:%M:%S")
                    ren_age_min = (datetime.now() - ts).total_seconds() / 60
    except Exception:
        pass
    ren_status = classify(ren_age_min is not None and ren_age_min <= 60, degraded=ren_age_min is not None and ren_age_min > 10)
    lines.append(f"Ren heartbeat {'never' if ren_age_min is None else f'{ren_age_min:.0f}m ago'} — {ren_status}")
    statuses.append(ren_status)
    if "HEALTHY" not in ren_status:
        actions.append(f"Ren heartbeat {'never' if ren_age_min is None else f'{ren_age_min:.0f}m ago'} — check network_coordinator daemon")

    vera_errors = 0
    today = datetime.now(TZ).strftime("%Y-%m-%d")
    try:
        for line in open(LOGS_DIR / "vera.log", errors="replace"):
            if line.startswith(f"[{today}") and "[ERROR]" in line:
                vera_errors += 1
    except OSError:
        pass
    err_status = classify(vera_errors <= 5, degraded=vera_errors > 0)
    lines.append(f"Vera errors today: {vera_errors} — {err_status}")
    statuses.append(err_status)
    if vera_errors:
        actions.append(f"vera.log errors today: {vera_errors}")

    if any("CRITICAL" in s for s in statuses):
        overall = "\U0001f534 CRITICAL"
    elif any("DEGRADED" in s for s in statuses):
        overall = "\U0001f7e1 DEGRADED"
    else:
        overall = "\U0001f7e2 HEALTHY"

    return lines, actions, overall


def chinook_section(target_date: str) -> tuple[list[str], list[str]]:
    """Return (info_lines, needs_you_lines) for the Chinook Brief revenue path."""
    info: list[str] = []
    needs_you: list[str] = []

    article = WORKSPACE / "chinook_site" / "src" / "content" / "daily" / f"{target_date}.md"
    if article.exists():
        title = ""
        for line in article.read_text(errors="replace").splitlines():
            m = re.match(r'^title:\s*"(.*)"$', line)
            if m:
                title = m.group(1)
                break
        info.append(f"Today's digest: {title or '(untitled)'}")
    else:
        needs_you.append(f"No Chinook digest generated for {target_date} yet")

    queue_file = WORKSPACE / "research_synthesis" / "marketing" / "social_media" / "queue" / f"{target_date}.json"
    posted = queue_file.with_suffix(".posted")
    if queue_file.exists() and not posted.exists():
        needs_you.append('Chinook post queued — reply "approve chinook" to publish')

    ga4_ok = subprocess.run(
        ["python3", str(WORKSPACE / "research_synthesis" / "tools" / "payhip_ga4.py"), "--yesterday"],
        capture_output=True, check=False,
    ).returncode == 0
    if ga4_ok:
        views_file = WORKSPACE / "research_synthesis" / "marketing" / "analytics" / "daily_views_latest.json"
        if views_file.exists():
            d = json.loads(views_file.read_text())
            info.append(
                f"Yesterday's views: {d['date']} — {d['chinook_views']} site, "
                f"{d['payhip_views']} Payhip, {d['social_views']} social-referred"
            )
    else:
        info.append("Yesterday's views: unavailable (GA4 fetch failed)")

    mtd_ok = subprocess.run(
        ["python3", str(WORKSPACE / "research_synthesis" / "tools" / "payhip_ga4.py"), "--month-to-date"],
        capture_output=True, check=False,
    ).returncode == 0
    if mtd_ok:
        mtd_file = WORKSPACE / "research_synthesis" / "marketing" / "analytics" / "monthly_views_latest.json"
        if mtd_file.exists():
            m = json.loads(mtd_file.read_text())
            info.append(
                f"Month-to-date views ({m['month']}): {m['chinook_views']} site, "
                f"{m['payhip_views']} Payhip"
            )
    else:
        info.append("Month-to-date views: unavailable (GA4 fetch failed)")

    social_log = LOGS_DIR / "social_post_pipeline.log"
    if social_log.exists():
        tail = social_log.read_text(errors="replace").splitlines()[-5:]
        if any("ABORT: No drafts in pool" in l for l in tail):
            info.append("social_post_pipeline: draft pool empty (product_watchdog should refill)")

    return info, needs_you


def vector_context() -> str:
    db = OS_ROOT / "memory" / "vectors" / "index.db"
    if not db.exists():
        return ""
    try:
        out = subprocess.run(
            ["python3", str(OS_ROOT / "system" / "scripts" / "ingest_vectors.py"),
             "--query", "priority business signal this week", "--collection", "agent_memory", "--results", "2"],
            capture_output=True, text=True, timeout=30, check=False,
        ).stdout
        return "\n".join(out.splitlines()[:20])
    except Exception:
        return ""


def vera_flags() -> list[str]:
    path = OS_ROOT / "system" / "vera" / "brief_flags.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
        generated = data.get("generated_at", "")
        if generated:
            import dateutil.parser
            dt = dateutil.parser.parse(generated)
            age_hours = (datetime.now(dt.tzinfo) - dt).total_seconds() / 3600
            if age_hours > 24:
                return []
        return list(data.get("flags", []))
    except Exception:
        return []


def build_message(target_date: str) -> str:
    dow_long = datetime.strptime(target_date, "%Y-%m-%d").strftime("%A")
    date_disp = datetime.strptime(target_date, "%Y-%m-%d").strftime("%A %b %-d")

    now = time.time()
    job_problems, jobs_ok, jobs_checked = check_jobs(now)
    infra_lines, infra_actions, overall = infra_checks()
    chinook_info, chinook_needs_you = chinook_section(target_date)
    drift = subprocess.run(
        ["python3", str(OS_ROOT / "system" / "scripts" / "check_scheduler_consistency.py")],
        capture_output=True, text=True, check=False,
    )
    drift_count = len(drift.stdout.strip().splitlines()) if drift.returncode != 0 else 0

    needs_you = list(chinook_needs_you) + list(job_problems) + list(vera_flags())

    parts = [f"\U0001f4c5 {date_disp}"]

    if needs_you:
        parts.append("\n\U0001f534 Needs you\n" + "\n".join(f"- {n}" for n in needs_you))

    parts.append("\n\U0001f4f0 Chinook Brief\n" + "\n".join(f"  {l}" for l in chinook_info))

    job_summary = f"Jobs: {jobs_ok}/{jobs_checked} clean"
    system_lines = [job_summary] + infra_lines + [f"Scheduler drift: {drift_count} issue(s)"]
    parts.append(f"\n⚙️ System — {overall}\n" + "\n".join(f"  {l}" for l in system_lines))

    if infra_actions:
        parts.append("\n\U0001f6a8 Action items\n" + "\n".join(f"- {a}" for a in infra_actions))

    return "\n".join(parts)


def demo() -> None:
    """Smoke test: a fixture log with a Traceback must be flagged, not swallowed."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        bad_log = Path(td) / "fixture_job.log"
        bad_log.write_text("[fixture_job] starting\nTraceback (most recent call last):\n  boom\n")
        good_log = Path(td) / "good_job.log"
        good_log.write_text("[good_job] done OK\n")

        fake_cron = [
            ("0 6 * * *", f">> {bad_log}"),
            ("0 7 * * *", f">> {good_log}"),
        ]
        orig_read_crontab = scc.read_crontab
        scc.read_crontab = lambda: fake_cron
        try:
            problems, ok, checked = check_jobs(time.time())
        finally:
            scc.read_crontab = orig_read_crontab

        assert checked == 2, f"expected 2 jobs checked, got {checked}"
        assert ok == 1, f"expected 1 healthy job, got {ok}"
        assert any("Traceback" in p for p in problems), f"fixture failure not detected: {problems}"
        print("demo: OK — failing job detected, healthy job not falsely flagged")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    if args.demo:
        demo()
        return 0

    target_date = args.date or datetime.now(TZ).strftime("%Y-%m-%d")
    print(build_message(target_date))
    return 0


if __name__ == "__main__":
    sys.exit(main())
