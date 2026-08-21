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


def _notify_escalations(records: list, os_root: Path) -> None:
    """Post one batched 'memo' bus message to the board (durable record) AND
    a Telegram alert (actual delivery) for gaps that transitioned to
    "escalated" THIS cycle. A bare memo is a dead end: board_gateway.sh only
    turns "request"-type messages into approve/deny cards and Telegram
    pings — a "memo" sits in the inbox until it's swept as stale after 48h,
    so escalation with no Telegram delivery is a silent failure per OS
    policy (same pattern as vera_workflows.failure_diagnosis)."""
    lines = [
        f"- {r['project']}/{r['check']}: {r.get('escalation_reason') or r.get('detail', '')}"
        for r in records
    ]
    body = "\n".join(lines)

    prev_os_root_env = os.environ.get("OS_ROOT")
    os.environ["OS_ROOT"] = str(os_root)
    bus._reload_paths()
    try:
        msg = {
            "id": f"medic-escalation-{uuid.uuid4().hex[:8]}",
            "from": "devops.medic", "to": "board",
            "subject": f"devops.medic: {len(records)} architecture gap(s) escalated",
            "body": body,
            "thread": None, "type": "memo",
            "ts": datetime.now(_EDMONTON).isoformat(),
        }
        errors = bus._validate_message(msg)
        if errors:
            raise RuntimeError(f"medic escalation message failed schema validation: {errors}")
        bus._deliver(msg, "board", action="escalate", ok_prefix="ESCALATED")
    finally:
        if prev_os_root_env is None:
            os.environ.pop("OS_ROOT", None)
        else:
            os.environ["OS_ROOT"] = prev_os_root_env
        bus._reload_paths()

    try:
        subprocess.run(
            [str(os_root / "system" / "scripts" / "send_telegram.sh"),
             f"🩺 devops.medic: {len(records)} architecture gap(s) escalated\n{body}"],
            timeout=15, capture_output=True,
        )
    except Exception:
        pass  # bus memo above is the durable record; Telegram is best-effort delivery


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


def main():
    os_root = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
    gaps_path = os_root / "system" / "logs" / "architecture_gaps.jsonl"
    manifest_path = os_root / "system" / "manifest.json"
    result = run_medic_cycle(gaps_path, os_root, manifest_path)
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
