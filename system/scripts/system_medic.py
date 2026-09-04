#!/usr/bin/env python3
"""
system_medic.py — tenet-compliance repair loop. Reads open gaps from
system/logs/architecture_gaps.jsonl, drafts a deterministic fix for known
check types, submits it through the self_modify SecOps gate, and applies it
on approval. Denied/escalated repairs retry up to 3 attempts, then escalate
to the human digest (board inbox).

Usage: system_medic.py
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

_EDMONTON = ZoneInfo("America/Edmonton")
_MAX_ATTEMPTS = 3

sys.path.insert(0, str(Path(__file__).parent))
import secops_review  # noqa: E402
import bus  # noqa: E402


# ---------------------------------------------------------------------------
# Deterministic fixers — one per known check name. Each returns a unified
# diff string that adds ONE field to the project's PROJECT.yaml, or None if
# there is no automated fixer for this check (caller escalates immediately).
# ---------------------------------------------------------------------------

def _fixer_idempotency_key(pdata_text: str) -> str:
    return pdata_text + "idempotency_key: \"TODO: describe dedup/lock strategy — medic default\"\n"


def _fixer_recovery_behavior(pdata_text: str) -> str:
    return pdata_text + "recovery_behavior: retry_safe\n"


def _fixer_scale_bound(pdata_text: str) -> str:
    return pdata_text + "scale_bound: \"TODO: describe this agent's cap — medic default\"\n"


_FIXER_FIELDS = {
    "idempotency_key_missing": ("idempotency_key", '"TODO: describe dedup/lock strategy — medic default"'),
    "recovery_behavior_missing": ("recovery_behavior", "retry_safe"),
    "scale_bound_missing": ("scale_bound", '"TODO: describe this agent\'s cap — medic default"'),
}

_FIXERS = {
    "idempotency_key_missing": _fixer_idempotency_key,
    "recovery_behavior_missing": _fixer_recovery_behavior,
    "scale_bound_missing": _fixer_scale_bound,
}


def _find_agent_block(lines: list, agent_id: str):
    """Locate a `- agent_id: <id>` list entry in a multi-agent PROJECT.yaml's
    line list. Returns (insert_at, child_indent) — the line index to insert a
    new sibling field at (just after the block's last non-blank line, before
    the next entry/EOF) and the indent width that field's key needs to line
    up with its siblings (e.g. `name:`, `capabilities:`). None if not found."""
    dash_re = re.compile(r'^(\s*)-\s*agent_id:\s*["\']?' + re.escape(agent_id) + r'["\']?\s*$')
    start = dash_indent = None
    for i, line in enumerate(lines):
        m = dash_re.match(line.rstrip("\n"))
        if m:
            start, dash_indent = i, len(m.group(1))
            break
    if start is None:
        return None

    end = len(lines)
    for j in range(start + 1, len(lines)):
        stripped = lines[j].rstrip("\n")
        if not stripped.strip():
            continue
        if len(stripped) - len(stripped.lstrip(" ")) <= dash_indent:
            end = j
            break

    insert_at = end
    while insert_at > start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    return insert_at, dash_indent + 2


def draft_fix(gap: dict, project_root: Path):
    """Return a unified diff string for the target PROJECT.yaml, or None if
    this check has no known deterministic fixer."""
    target_rel = f"workspace/{gap['project']}/PROJECT.yaml"
    target_abs = project_root / "PROJECT.yaml"
    original = target_abs.read_text()
    if not original.endswith("\n"):
        original += "\n"
    orig_lines = original.splitlines(keepends=True)

    pdata = yaml.safe_load(original) or {}
    multi_agent = isinstance(pdata.get("agents"), list)

    if multi_agent:
        field = _FIXER_FIELDS.get(gap["check"])
        agent_id = gap.get("agent_id")
        if field is None or not agent_id:
            return None
        located = _find_agent_block(orig_lines, agent_id)
        if located is None:
            return None
        insert_at, child_indent = located
        key, value = field
        new_line = f"{' ' * child_indent}{key}: {value}\n"
        new_lines = orig_lines[:insert_at] + [new_line] + orig_lines[insert_at:]
        diff = (
            f"--- a/{target_rel}\n"
            f"+++ b/{target_rel}\n"
            f"@@ -{insert_at},0 +{insert_at + 1},1 @@\n"
            f"+{new_line.rstrip(chr(10))}\n"
        )
        return diff

    fixer = _FIXERS.get(gap["check"])
    if fixer is None:
        return None
    fixed = fixer(original)
    new_lines = fixed.splitlines(keepends=True)
    added = new_lines[len(orig_lines):]
    diff = (
        f"--- a/{target_rel}\n"
        f"+++ b/{target_rel}\n"
        f"@@ -{len(orig_lines)},0 +{len(orig_lines) + 1},{len(added)} @@\n"
    )
    for line in added:
        diff += "+" + line.rstrip("\n") + "\n"
    return diff


# ---------------------------------------------------------------------------
# Gate submission — wraps secops_review.review() directly (no shell-out),
# so this stays unit-testable and callable from cron without the gateway's
# inbox-sweep machinery, which this loop doesn't need (one request per gap).
# ---------------------------------------------------------------------------

def _sha256_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _review(request: dict, os_root: Path) -> dict:
    req_path = os_root / "system" / "bus" / "secops" / "inbox" / f"{request['id']}.json"
    req_path.parent.mkdir(parents=True, exist_ok=True)
    req_path.write_text(json.dumps(request))
    try:
        return secops_review.review(req_path)
    finally:
        # Verdict is captured in the returned dict; the request file is
        # working-tree cruft once review() has read it.
        req_path.unlink(missing_ok=True)


def _apply_diff(diff_text: str, os_root: Path, target_rel: str) -> str:
    """Apply a unified diff via `git apply` + commit. Returns the commit hash.

    Stages ONLY `target_rel` (never `git add -A`) so an unrelated dirty file
    in the repo at repair time can't get swept into an autonomous commit —
    that would break `git revert`'s rollback guarantee for this repair.
    """
    diff_fh = tempfile.NamedTemporaryFile(
        mode="w", suffix=".diff", delete=False, prefix="medic_apply_")
    try:
        diff_fh.write(diff_text)
        diff_fh.close()
        # --unidiff-zero: our diffs are pure insertions (0 context lines).
        # Without it, git apply's fuzzy context matching can anchor a
        # mid-file insertion at the wrong occurrence of an ambiguous line
        # (e.g. another agent block ending the same way) instead of the
        # exact line number the hunk header specifies.
        subprocess.run(["git", "apply", "--unidiff-zero", diff_fh.name], cwd=os_root, check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "add", "--", target_rel], cwd=os_root, check=True,
                       capture_output=True, text=True)

        staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=os_root,
                                check=True, capture_output=True, text=True).stdout.splitlines()
        if staged != [target_rel]:
            raise RuntimeError(
                f"medic staged {staged!r}, expected exactly [{target_rel!r}] — refusing to commit")

        subprocess.run(
            ["git", "commit", "-m", "fix(architecture): devops.medic tenet-compliance repair",
             "--author", "devops.medic <noreply@agentic-os>"],
            cwd=os_root, check=True, capture_output=True, text=True,
        )
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=os_root, check=True,
                                capture_output=True, text=True).stdout.strip()
        return commit
    finally:
        os.unlink(diff_fh.name)


_CHECK_TO_TARGET_CLASS = {
    "idempotency_key_missing": "script_edit",
    "recovery_behavior_missing": "script_edit",
    "scale_bound_missing": "script_edit",
}


def _build_request(gap: dict, diff_text: str, os_root: Path) -> dict:
    payload_dir = os_root / "data" / "secops" / "self_modify"
    payload_dir.mkdir(parents=True, exist_ok=True)
    req_id = f"medic-{gap['project']}-{gap['check']}-{uuid.uuid4().hex[:8]}"
    payload_path = payload_dir / f"{req_id}.diff"
    payload_bytes = diff_text.encode()
    payload_path.write_bytes(payload_bytes)
    target_rel = f"workspace/{gap['project']}/PROJECT.yaml"
    return {
        "id": req_id, "from": "devops.medic", "to": "secops",
        "subject": f"repair: {gap['project']}/{gap['check']}",
        "body": gap.get("detail", ""), "thread": None, "type": "request",
        "ts": datetime.now(_EDMONTON).isoformat(),
        "action": {
            "class": "self_modify",
            "platform": "internal",
            "target_url": target_rel,
            "value_usd": 0,
            "payload_digest": _sha256_bytes(payload_bytes),
            "payload_path": str(payload_path.relative_to(os_root)),
            "sub_type": _CHECK_TO_TARGET_CLASS.get(gap["check"], "script_edit"),
        },
    }


# ---------------------------------------------------------------------------
# Main cycle
# ---------------------------------------------------------------------------

def _read_gap_lines(gaps_path: Path) -> list:
    if not gaps_path.exists():
        return []
    return [json.loads(line) for line in gaps_path.read_text().splitlines() if line.strip()]


def _write_gap_lines(gaps_path: Path, records: list) -> None:
    gaps_path.write_text("\n".join(json.dumps(r) for r in records) + ("\n" if records else ""))


def _notify(subject: str, body: str, telegram_text: str, os_root: Path,
            id_prefix: str) -> None:
    """Post one 'memo' bus message to the board (durable record) AND a
    Telegram alert (actual delivery). A bare memo is a dead end:
    board_gateway.sh only turns "request"-type messages into approve/deny
    cards and Telegram pings — a "memo" sits in the inbox until it's swept
    as stale after 48h, so escalation with no Telegram delivery is a silent
    failure per OS policy (same pattern as vera_workflows.failure_diagnosis).
    Shared by the tenet-gap escalation path and the runtime-failure sweep."""
    prev_os_root_env = os.environ.get("OS_ROOT")
    os.environ["OS_ROOT"] = str(os_root)
    bus._reload_paths()
    try:
        msg = {
            "id": f"{id_prefix}-{uuid.uuid4().hex[:8]}",
            "from": "devops.medic", "to": "board",
            "subject": subject,
            "body": body,
            "thread": None, "type": "memo",
            "ts": datetime.now(_EDMONTON).isoformat(),
        }
        errors = bus._validate_message(msg)
        if errors:
            raise RuntimeError(f"medic message failed schema validation: {errors}")
        bus._deliver(msg, "board", action="escalate", ok_prefix="ESCALATED")
    finally:
        if prev_os_root_env is None:
            os.environ.pop("OS_ROOT", None)
        else:
            os.environ["OS_ROOT"] = prev_os_root_env
        bus._reload_paths()

    try:
        subprocess.run(
            [str(os_root / "system" / "scripts" / "send_telegram.sh"), telegram_text],
            timeout=15, capture_output=True,
        )
    except Exception:
        pass  # bus memo above is the durable record; Telegram is best-effort delivery


def _notify_escalations(records: list, os_root: Path) -> None:
    lines = [
        f"- {r['project']}/{r['check']}: {r.get('escalation_reason') or r.get('detail', '')}"
        for r in records
    ]
    body = "\n".join(lines)
    subject = f"devops.medic: {len(records)} architecture gap(s) escalated"
    _notify(subject, body, f"🩺 {subject}\n{body}", os_root, "medic-escalation")


def run_medic_cycle(gaps_path: Path, os_root: Path, manifest_path: Path) -> dict:
    records = _read_gap_lines(gaps_path)
    result = {"applied": 0, "denied_or_escalated": 0, "escalated_final": 0}
    new_escalations = []  # records that transition to "escalated" THIS cycle

    try:
        for idx, record in enumerate(records):
            if record.get("status") != "open":
                continue

            try:
                project_root = os_root / "workspace" / record["project"]
                diff_text = draft_fix(record, project_root)

                if diff_text is None:
                    record["status"] = "escalated"
                    record["escalation_reason"] = "no automated fixer for this check"
                    result["escalated_final"] += 1
                    new_escalations.append(record)
                    records[idx] = record
                    continue

                target_rel = f"workspace/{record['project']}/PROJECT.yaml"
                request = _build_request(record, diff_text, os_root)
                verdict = _review(request, os_root)

                if verdict["decision"] == "approved":
                    try:
                        commit = _apply_diff(diff_text, os_root, target_rel)
                        record["status"] = "closed"
                        record["closed_commit"] = commit
                        result["applied"] += 1
                    except (subprocess.CalledProcessError, RuntimeError) as e:
                        # Apply/commit failed — treat like a denial so bookkeeping
                        # (attempts + cap) still advances instead of retrying
                        # forever outside the 3-attempt-cap guarantee.
                        record["attempts"] = record.get("attempts", 0) + 1
                        result["denied_or_escalated"] += 1
                        record["escalation_reason"] = f"apply failed: {e}"
                        if record["attempts"] >= _MAX_ATTEMPTS:
                            record["status"] = "escalated"
                            record["escalation_reason"] = f"denied/escalated {record['attempts']}x (last: apply failed)"
                            result["escalated_final"] += 1
                            new_escalations.append(record)
                else:
                    record["attempts"] = record.get("attempts", 0) + 1
                    result["denied_or_escalated"] += 1
                    if record["attempts"] >= _MAX_ATTEMPTS:
                        record["status"] = "escalated"
                        record["escalation_reason"] = f"denied/escalated {record['attempts']}x"
                        result["escalated_final"] += 1
                        new_escalations.append(record)
            except (subprocess.CalledProcessError, RuntimeError, yaml.YAMLError, OSError) as e:
                # Anything unexpected in this record's handling (malformed
                # PROJECT.yaml, a project directory deleted mid-cycle, an
                # OSError building the request, etc.) is treated as a
                # denial — bookkeeping advances instead of this record's
                # (and every later record's) status being silently lost.
                record["attempts"] = record.get("attempts", 0) + 1
                result["denied_or_escalated"] += 1
                record["escalation_reason"] = f"error: {e}"
                if record["attempts"] >= _MAX_ATTEMPTS:
                    record["status"] = "escalated"
                    record["escalation_reason"] = f"denied/escalated {record['attempts']}x (last: error: {e})"
                    result["escalated_final"] += 1
                    new_escalations.append(record)

            records[idx] = record
    finally:
        # Always persist bookkeeping, even if a record's handling raised
        # something not caught above — a partial batch must not lose the
        # status of records already processed earlier in this cycle.
        _write_gap_lines(gaps_path, records)

    if new_escalations:
        _notify_escalations(new_escalations, os_root)

    return result


# ---------------------------------------------------------------------------
# Runtime-failure sweep — events.jsonl run_end/outcome=error is the one
# signal every common.sh-sourcing script already emits on crash, and until
# this sweep existed nothing in the OS read it (844 silent failed runs in
# the 7 days before this was added, chinook_daily's 2026-09-01 crash among
# them). Separate input from the tenet-gap loop above: this reacts to
# *runtime* crashes, not PROJECT.yaml field gaps.
# ---------------------------------------------------------------------------

_RUNTIME_STATE_PATH_REL = "data/secops/medic_runtime_state.json"
_REPAIR_BUILD_FLAG_REL = "data/vera/medic_repair_build_flag"
_ALERT_SUPPRESS_HOURS = 24
_LOG_TAIL_LINES = 60


def _load_runtime_state(os_root: Path) -> dict:
    state_path = os_root / _RUNTIME_STATE_PATH_REL
    if not state_path.exists():
        return {"offset": 0, "alerted": {}, "last_build_date": None, "build_attempted": {}}
    try:
        state = json.loads(state_path.read_text())
    except (json.JSONDecodeError, OSError):
        return {"offset": 0, "alerted": {}, "last_build_date": None, "build_attempted": {}}
    state.setdefault("offset", 0)
    state.setdefault("alerted", {})
    state.setdefault("last_build_date", None)
    state.setdefault("build_attempted", {})
    return state


def _save_runtime_state(os_root: Path, state: dict) -> None:
    state_path = os_root / _RUNTIME_STATE_PATH_REL
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def _count_new_run_end_errors(events_path: Path, offset: int) -> tuple[dict, int]:
    """Returns ({agent: error_count}, new_offset). Seeks rather than
    re-reading the whole file each cycle — events.jsonl is multi-MB and
    unrotated. If the file shrank (rotated/truncated) since last time,
    restarts from 0 rather than seeking past EOF."""
    if not events_path.exists():
        return {}, offset
    size = events_path.stat().st_size
    start = offset if offset <= size else 0
    counts: dict = {}
    with events_path.open("r", errors="replace") as f:
        f.seek(start)
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("op") == "run_end" and rec.get("outcome") == "error":
                agent = rec.get("agent", "unknown")
                counts[agent] = counts.get(agent, 0) + 1
        new_offset = f.tell()
    return counts, new_offset


def _write_repair_flag(os_root: Path, agent_id: str, agent_cfg: dict, fail_count: int) -> bool:
    """Drops a claude -p repair work order for telegram_daemon.py's
    BuildManager to pick up (same pattern as chinook_monthly.py's monthly
    build flag — reused, not forked, so it goes through the single
    worktree/single-flight lock BuildManager already enforces). Returns
    False without writing if a flag is already queued — never clobber a
    request the daemon hasn't consumed yet."""
    flag_path = os_root / _REPAIR_BUILD_FLAG_REL
    if flag_path.exists():
        return False

    automation = agent_cfg.get("automation") or {}
    log_rel = automation.get("log", f"system/logs/{agent_id}.log")
    script = automation.get("script", "unknown")
    log_path = os_root / log_rel
    tail = ""
    if log_path.exists():
        lines = log_path.read_text(errors="replace").splitlines()
        tail = "\n".join(lines[-_LOG_TAIL_LINES:])

    request = f"""medic repair: {agent_id} has failed {fail_count} run(s) since the
last check (system/logs/events.jsonl run_end/outcome=error).

Script: {script}
Log: {log_rel}

Find the root cause of the failure and fix it — do not just catch/suppress
the exception. Read the log tail below, trace the failure to its source in
the script, and commit a fix on this branch.

Last {_LOG_TAIL_LINES} lines of {log_rel}:
{tail}
"""
    flag_path.parent.mkdir(parents=True, exist_ok=True)
    flag_path.write_text(request)
    return True


def sweep_runtime_failures(os_root: Path, manifest: dict) -> dict:
    state = _load_runtime_state(os_root)
    events_path = os_root / "system" / "logs" / "events.jsonl"
    counts, new_offset = _count_new_run_end_errors(events_path, state["offset"])
    state["offset"] = new_offset

    now = datetime.now(_EDMONTON)
    alerted = state["alerted"]
    new_agents = {}
    for agent, count in counts.items():
        last = alerted.get(agent)
        if last:
            try:
                age_hours = (now - datetime.fromisoformat(last)).total_seconds() / 3600
                if age_hours < _ALERT_SUPPRESS_HOURS:
                    continue
            except ValueError:
                pass
        new_agents[agent] = count

    if new_agents:
        lines = [f"- {a}: {c} failed run(s)" for a, c in
                 sorted(new_agents.items(), key=lambda kv: -kv[1])]
        body = "\n".join(lines)
        subject = f"devops.medic: {len(new_agents)} agent(s) failing"
        _notify(subject, body, f"🛠️ {subject}\n{body}", os_root, "medic-runtime")
        for a in new_agents:
            alerted[a] = now.isoformat()
        state["alerted"] = alerted

    build_target = None
    today_str = now.date().isoformat()
    manifest_agents = (manifest or {}).get("agents", {})
    if new_agents and state.get("last_build_date") != today_str:
        build_attempted = state["build_attempted"]
        eligible = [
            a for a in new_agents
            if a in manifest_agents
            and (manifest_agents[a].get("automation") or {}).get("script")
            and a not in build_attempted
        ]
        eligible.sort(key=lambda a: -new_agents[a])
        if eligible:
            build_target = eligible[0]
            if _write_repair_flag(os_root, build_target, manifest_agents[build_target],
                                   new_agents[build_target]):
                state["last_build_date"] = today_str
                build_attempted[build_target] = now.isoformat()
                state["build_attempted"] = build_attempted
            else:
                build_target = None  # a repair build is already queued

    _save_runtime_state(os_root, state)
    return {"alerted": sorted(new_agents), "build_target": build_target}


# ---------------------------------------------------------------------------
# Trigger-frequency sweep — a rule whose trigger type promises "fires only
# when something is actually pending" (file_nonempty) but in practice fires
# on nearly every Vera pass is a correctness bug in the trigger evaluator,
# not a crash — the runtime sweep above has no way to see it (confirmed
# 2026-09-02: secops_inbox_pending pointed file_nonempty at a directory,
# which always looked "nonempty" via the st_size fallback, and fired on
# every single pass regardless of whether the SecOps inbox held anything).
# ---------------------------------------------------------------------------

_TRIGGER_FREQ_STATE_PATH_REL = "data/secops/medic_trigger_freq_state.json"
_TRIGGER_FREQ_WINDOW = 50        # passes of rolling history kept per rule
_TRIGGER_FREQ_MIN_SAMPLES = 20   # don't judge a rule on a handful of passes
_TRIGGER_FREQ_THRESHOLD = 0.9    # fire rate at/above this looks unconditional


def _load_trigger_freq_state(os_root: Path) -> dict:
    state_path = os_root / _TRIGGER_FREQ_STATE_PATH_REL
    if not state_path.exists():
        return {"offset": 0, "history": {}, "alerted": {}}
    try:
        state = json.loads(state_path.read_text())
    except (json.JSONDecodeError, OSError):
        return {"offset": 0, "history": {}, "alerted": {}}
    state.setdefault("offset", 0)
    state.setdefault("history", {})
    state.setdefault("alerted", {})
    return state


def _save_trigger_freq_state(os_root: Path, state: dict) -> None:
    state_path = os_root / _TRIGGER_FREQ_STATE_PATH_REL
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def _watched_rule_ids(os_root: Path) -> list:
    """file_nonempty is the only trigger type documented as conditional on
    actual pending content — state_age/flag_newer_than_state rules are
    expected to fire on close to every eligible pass by design, so watching
    them here would just be false-positive noise."""
    rules_path = os_root / "system" / "vera" / "rules.yaml"
    try:
        doc = yaml.safe_load(rules_path.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return []
    return [
        r["id"] for r in doc.get("rules", [])
        if (r.get("trigger") or {}).get("type") == "file_nonempty"
    ]


_VERA_RULE_FIRED_RE = re.compile(r"\[INFO\] \[vera\] \[([A-Za-z0-9_]+)\]")


def _scan_new_vera_passes(log_path: Path, offset: int) -> tuple:
    """Returns (list of {rule_id fired this pass}, new_offset) for every
    complete '=== vera start ===' .. '=== vera end ===' pass found after
    offset. An in-progress pass still open at EOF is left for next time."""
    if not log_path.exists():
        return [], offset
    size = log_path.stat().st_size
    start = offset if offset <= size else 0
    passes = []
    current = None
    consumed = start
    with log_path.open("r", errors="replace") as f:
        f.seek(start)
        while True:
            line = f.readline()  # not `for line in f` — that disables f.tell()
            if not line:
                break
            if "=== vera start ===" in line:
                current = set()
            elif "=== vera end ===" in line:
                if current is not None:
                    passes.append(current)
                    current = None
                consumed = f.tell()
            elif current is not None:
                m = _VERA_RULE_FIRED_RE.search(line)
                if m:
                    current.add(m.group(1))
    return passes, consumed


def sweep_trigger_frequency(os_root: Path) -> dict:
    state = _load_trigger_freq_state(os_root)
    log_path = os_root / "system" / "logs" / "vera.log"
    passes, new_offset = _scan_new_vera_passes(log_path, state["offset"])
    state["offset"] = new_offset

    watched = _watched_rule_ids(os_root)
    history = state["history"]
    for rule_id in watched:
        hist = history.setdefault(rule_id, [])
        for fired in passes:
            hist.append(1 if rule_id in fired else 0)
        del hist[:-_TRIGGER_FREQ_WINDOW]
    state["history"] = history

    now = datetime.now(_EDMONTON)
    alerted = state["alerted"]
    flagged = {}
    for rule_id in watched:
        hist = history.get(rule_id, [])
        if len(hist) < _TRIGGER_FREQ_MIN_SAMPLES:
            continue
        rate = sum(hist) / len(hist)
        if rate < _TRIGGER_FREQ_THRESHOLD:
            continue
        last = alerted.get(rule_id)
        if last:
            try:
                age_hours = (now - datetime.fromisoformat(last)).total_seconds() / 3600
                if age_hours < _ALERT_SUPPRESS_HOURS:
                    continue
            except ValueError:
                pass
        flagged[rule_id] = rate

    if flagged:
        lines = [
            f"- {rid}: fired {rate:.0%} of the last {len(history[rid])} Vera passes "
            "— trigger type is file_nonempty but behaves unconditional, check the evaluator"
            for rid, rate in sorted(flagged.items(), key=lambda kv: -kv[1])
        ]
        body = "\n".join(lines)
        subject = f"devops.medic: {len(flagged)} Vera trigger(s) firing abnormally often"
        _notify(subject, body, f"🛠️ {subject}\n{body}", os_root, "medic-trigger-freq")
        for rid in flagged:
            alerted[rid] = now.isoformat()
        state["alerted"] = alerted

    _save_trigger_freq_state(os_root, state)
    return {"flagged": sorted(flagged)}


def main():
    os_root = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
    gaps_path = os_root / "system" / "logs" / "architecture_gaps.jsonl"
    manifest_path = os_root / "system" / "manifest.json"
    result = run_medic_cycle(gaps_path, os_root, manifest_path)

    try:
        manifest = json.loads(manifest_path.read_text())
    except (OSError, json.JSONDecodeError):
        manifest = {}
    result["runtime_sweep"] = sweep_runtime_failures(os_root, manifest)
    result["trigger_freq_sweep"] = sweep_trigger_frequency(os_root)

    print(json.dumps(result))


if __name__ == "__main__":
    import fcntl
    lock_dir = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")) / "system" / "locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_fh = open(lock_dir / "system_medic.lock", "w")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("[system_medic] another instance is running — skipping this run")
        sys.exit(0)
    main()
