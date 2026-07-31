#!/usr/bin/env python3
"""
bus.py — File bus CLI for the Agentic OS.

Commands:
  send     Validate and deliver a message to a recipient's inbox.
  validate Validate a message JSON file against schema.json without writing.
  list     List messages in an agent's inbox or processed dir.

Schema: system/bus/schema.json (single validation source, ground rule 3)
Inbox:  system/bus/<agent_id>/inbox/<ts>-<id>.json
RFCs:   system/bus/_open/<ts>-<id>.json  (to: "_open")

Learning messages additionally append a pointer line to memory/agents/<agent_id>.md.
All actions log structured lines to system/logs/bus.log.

Usage:
  python3 bus.py send <message.json>
  python3 bus.py validate <message.json>
  python3 bus.py list <agent_id> [--folder processed]
"""

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")
_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
_BUS_DIR = _OS_ROOT / "system" / "bus"
_SCHEMA_PATH = _BUS_DIR / "schema.json"
_MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
_MEMORY_AGENTS_DIR = _OS_ROOT / "memory" / "agents"
_LOG_PATH = _OS_ROOT / "system" / "logs" / "bus.log"

# Allow tests to retarget these module-level paths
def _reload_paths():
    """Called by tests after setting OS_ROOT env var."""
    global _OS_ROOT, _BUS_DIR, _SCHEMA_PATH, _MANIFEST_PATH, _MEMORY_AGENTS_DIR, _LOG_PATH
    _OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
    _BUS_DIR = _OS_ROOT / "system" / "bus"
    _SCHEMA_PATH = _BUS_DIR / "schema.json"
    _MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
    _MEMORY_AGENTS_DIR = _OS_ROOT / "memory" / "agents"
    _LOG_PATH = _OS_ROOT / "system" / "logs" / "bus.log"


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def _log(action: str, outcome: str, detail: str = "") -> None:
    """Write a structured log line to bus.log."""
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(_EDMONTON).isoformat()
    line = f"{ts}\tagent=bus\taction={action}\toutcome={outcome}"
    if detail:
        line += f"\tdetail={detail}"
    run_id = os.environ.get("AOS_RUN_ID", "")
    if run_id:
        line += f"\trun_id={run_id}"
    with _LOG_PATH.open("a") as f:
        f.write(line + "\n")


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------

def _load_schema() -> dict:
    if not _SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Schema not found: {_SCHEMA_PATH}")
    return json.loads(_SCHEMA_PATH.read_text())


def _load_manifest() -> dict:
    if not _MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Manifest not found: {_MANIFEST_PATH}")
    return json.loads(_MANIFEST_PATH.read_text())


def _validate_message(msg: dict) -> list[str]:
    """
    Validate msg against schema. Returns list of error strings (empty = valid).
    Does NOT depend on jsonschema — implements the fixed schema rules directly
    so there are zero extra dependencies.
    """
    schema = _load_schema()
    errors = []
    required = schema.get("required", [])
    props = schema.get("properties", {})

    # Required fields present
    for field in required:
        if field not in msg:
            errors.append(f"missing required field: {field!r}")

    if errors:
        return errors

    # No extra fields (additionalProperties: false)
    for key in msg:
        if key not in props:
            errors.append(f"unexpected field: {key!r}")

    # Type checks
    _TYPE_MAP = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}
    for field, spec in props.items():
        if field not in msg:
            continue
        val = msg[field]
        allowed_types = spec.get("type")
        if isinstance(allowed_types, list):
            # e.g. ["string", "null"] — explicit dispatch to avoid bool-as-int false positive
            ok = False
            for t in allowed_types:
                if t == "null":
                    ok = ok or (val is None)
                elif t in _TYPE_MAP:
                    py_type = _TYPE_MAP[t]
                    if t in ("integer", "number") and isinstance(val, bool):
                        pass  # bool must not pass as int/number
                    elif isinstance(val, py_type):
                        ok = True
            if not ok:
                errors.append(f"field {field!r}: expected one of {allowed_types}, got {type(val).__name__}")
        elif allowed_types == "string":
            if not isinstance(val, str):
                errors.append(f"field {field!r}: expected string, got {type(val).__name__}")
            elif spec.get("minLength", 0) > 0 and len(val) < spec["minLength"]:
                errors.append(f"field {field!r}: must not be empty")
        # Check enum constraint for string fields
        if allowed_types == "string" and "enum" in spec and val not in spec["enum"]:
            errors.append(f"field {field!r}: {val!r} not in {spec['enum']}")

    # Validate optional `action` object (present only on type=request messages)
    if "action" in msg:
        action = msg["action"]
        if not isinstance(action, dict):
            errors.append("field 'action': must be an object")
        else:
            action_spec = props.get("action", {})
            action_req = action_spec.get("required", [])
            action_props = action_spec.get("properties", {})
            for req_field in action_req:
                if req_field not in action:
                    errors.append(f"action.{req_field!r}: missing required field")
            for key in action:
                if key not in action_props:
                    errors.append(f"action.{key!r}: unexpected field")
            # class enum
            if "class" in action:
                allowed = action_props.get("class", {}).get("enum", [])
                if action["class"] not in allowed:
                    errors.append(f"action.class {action['class']!r} not in {allowed}")
            # value_usd non-negative number
            if "value_usd" in action:
                v = action["value_usd"]
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    errors.append("action.value_usd: must be a number")
                elif v < 0:
                    errors.append("action.value_usd: must be >= 0")
            # payload_digest pattern sha256:<64 hex chars>
            if "payload_digest" in action:
                import re as _re
                if not _re.match(r"^sha256:[0-9a-f]{64}$", action["payload_digest"]):
                    errors.append("action.payload_digest: must match sha256:<64-hex-chars>")
            # string minLength fields
            for str_field in ("platform", "target_url", "payload_path"):
                if str_field in action and not isinstance(action[str_field], str):
                    errors.append(f"action.{str_field}: must be a string")
                elif str_field in action and len(action[str_field]) == 0:
                    errors.append(f"action.{str_field}: must not be empty")

    # ts pattern check
    if "ts" in msg and isinstance(msg.get("ts"), str):
        import re
        pat = props["ts"].get("pattern", "")
        if pat and not re.match(pat, msg["ts"]):
            errors.append(
                f"field 'ts': {msg['ts']!r} does not match ISO-8601 pattern "
                f"(expected e.g. 2026-07-07T14:30:00-06:00)"
            )

    return errors


def _get_known_agent_ids() -> set[str]:
    """Return all agent_ids from the manifest plus the special '_open' channel."""
    try:
        manifest = _load_manifest()
        ids = set(manifest.get("agents", {}).keys())
    except Exception:
        ids = set()
    ids.add("_open")
    ids.add("board")
    return ids


# ---------------------------------------------------------------------------
# Inbox / path helpers
# ---------------------------------------------------------------------------

def _inbox_path(agent_id: str) -> Path:
    if agent_id == "_open":
        return _BUS_DIR / "_open"
    return _BUS_DIR / agent_id / "inbox"


def _processed_path(agent_id: str) -> Path:
    return _BUS_DIR / agent_id / "processed"


def _message_filename(msg: dict) -> str:
    # Sanitize ts for filename: replace colons and plus signs
    ts_safe = msg["ts"].replace(":", "").replace("+", "p").replace("-", "").replace("T", "T")
    return f"{ts_safe}-{msg['id']}.json"


def _ensure_agent_dirs(agent_id: str) -> None:
    """Lazily create inbox/ and processed/ for an agent (not for _open)."""
    if agent_id == "_open":
        _BUS_DIR.joinpath("_open").mkdir(parents=True, exist_ok=True)
        return
    _inbox_path(agent_id).mkdir(parents=True, exist_ok=True)
    _processed_path(agent_id).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Learning pointer
# ---------------------------------------------------------------------------

def _append_learning_pointer(agent_id: str, msg: dict) -> None:
    """Append one pointer line to memory/agents/<agent_id>.md for learning messages."""
    mem_file = _MEMORY_AGENTS_DIR / f"{agent_id}.md"
    _MEMORY_AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    line = (
        f"\n- [LEARNINGS INTAKE {msg['ts']}] From {msg['from']}: {msg['subject']} "
        f"(bus message {msg['id']}, thread={msg.get('thread')})\n"
    )
    with mem_file.open("a") as f:
        f.write(line)
    _log("learning_pointer", "ok", f"agent={agent_id} msg_id={msg['id']}")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_validate(args) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        _log("validate", "error", f"file_not_found={path}")
        return 1
    try:
        msg = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        print(f"ERROR: invalid JSON: {e}", file=sys.stderr)
        _log("validate", "error", f"invalid_json={path} err={e}")
        return 1
    errors = _validate_message(msg)
    if errors:
        for err in errors:
            print(f"INVALID: {err}", file=sys.stderr)
        _log("validate", "rejected", f"file={path} errors={len(errors)}: {'; '.join(errors)}")
        return 1
    # Check recipient is known
    known = _get_known_agent_ids()
    if msg.get("to") not in known:
        err = f"unknown recipient: {msg['to']!r} (not in manifest)"
        print(f"INVALID: {err}", file=sys.stderr)
        _log("validate", "rejected", f"file={path} {err}")
        return 1
    print(f"OK: message {msg['id']!r} is valid")
    _log("validate", "ok", f"file={path} id={msg.get('id')}")
    return 0


def cmd_send(args) -> int:
    path = Path(args.file)
    if not path.exists():
        print(f"ERROR: file not found: {path}", file=sys.stderr)
        _log("send", "error", f"file_not_found={path}")
        return 1
    try:
        msg = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        print(f"ERROR: invalid JSON: {e}", file=sys.stderr)
        _log("send", "error", f"invalid_json={path} err={e}")
        return 1

    # Validate schema
    errors = _validate_message(msg)
    if errors:
        for err in errors:
            print(f"REJECTED: {err}", file=sys.stderr)
        _log("send", "rejected", f"schema_errors={'; '.join(errors)} id={msg.get('id', '?')}")
        return 1

    msg.setdefault("run_id", os.environ.get("AOS_RUN_ID", ""))
    if not msg["run_id"]:
        del msg["run_id"]

    # Validate recipient
    known = _get_known_agent_ids()
    recipient = msg.get("to", "")
    if recipient not in known:
        err = f"unknown recipient: {recipient!r} (not in manifest)"
        print(f"REJECTED: {err}", file=sys.stderr)
        _log("send", "rejected", f"unknown_recipient={recipient} id={msg.get('id', '?')}")
        return 1

    return _deliver(msg, recipient, action="send", ok_prefix="SENT")


def _deliver(msg: dict, recipient: str, action: str, ok_prefix: str) -> int:
    """Shared atomic-write-and-log delivery, used by both cmd_send and cmd_propose."""
    _ensure_agent_dirs(recipient)
    dest_dir = _inbox_path(recipient)
    filename = _message_filename(msg)
    dest = dest_dir / filename

    # Atomic write: temp file in same dir, then rename
    fd, tmp = tempfile.mkstemp(dir=str(dest_dir), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(msg, f, indent=2)
            f.write("\n")
        os.rename(tmp, str(dest))
    except Exception as e:
        os.unlink(tmp)
        print(f"ERROR: write failed: {e}", file=sys.stderr)
        _log(action, "error", f"write_failed={e} id={msg.get('id', '?')}")
        return 1

    _log(action, "ok", f"id={msg['id']} from={msg['from']} to={recipient} type={msg['type']} dest={dest}")
    print(f"{ok_prefix}: {dest}")

    # Learning messages also append pointer to memory
    if msg.get("type") == "learning" and recipient not in ("_open", "board"):
        _append_learning_pointer(recipient, msg)

    return 0


def cmd_propose(args) -> int:
    from_agent = getattr(args, "from_")
    project = args.project
    subject = args.subject
    body = getattr(args, "body", "") or ""

    msg = {
        "id": f"propose-{project}-{int(time.time())}",
        "from": from_agent,
        "to": "board",
        "subject": subject,
        "body": body,
        "thread": None,
        "type": "task_proposal",
        "project": project,
        "ts": datetime.now(_EDMONTON).isoformat(),
    }

    errors = _validate_message(msg)
    if errors:
        for err in errors:
            print(f"REJECTED: {err}", file=sys.stderr)
        _log("propose", "rejected", f"schema_errors={'; '.join(errors)} from={from_agent}")
        return 1

    known = _get_known_agent_ids()
    if from_agent not in known:
        err = f"unknown sender: {from_agent!r} (not in manifest)"
        print(f"REJECTED: {err}", file=sys.stderr)
        _log("propose", "rejected", f"unknown_sender={from_agent}")
        return 1

    return _deliver(msg, "board", action="propose", ok_prefix="PROPOSED")


def cmd_list(args) -> int:
    agent_id = args.agent_id
    folder = getattr(args, "folder", "inbox")

    if agent_id == "_open":
        target = _BUS_DIR / "_open"
    elif folder == "processed":
        target = _processed_path(agent_id)
    else:
        target = _inbox_path(agent_id)

    if not target.exists():
        print(f"(empty — {target} does not exist)")
        return 0

    files = sorted(target.glob("*.json"))
    if not files:
        print(f"(no messages in {target})")
        return 0

    for f in files:
        try:
            msg = json.loads(f.read_text())
            print(f"  {f.name}  from={msg.get('from')} type={msg.get('type')} subject={msg.get('subject')!r}")
        except Exception:
            print(f"  {f.name}  [unreadable]")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Agentic OS file bus CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_send = sub.add_parser("send", help="Validate and deliver a message")
    p_send.add_argument("file", help="Path to message JSON file")

    p_val = sub.add_parser("validate", help="Validate a message without delivering")
    p_val.add_argument("file", help="Path to message JSON file")

    p_list = sub.add_parser("list", help="List messages for an agent")
    p_list.add_argument("agent_id", help="Agent ID (or '_open' for RFC channel)")
    p_list.add_argument("--folder", choices=["inbox", "processed"], default="inbox")

    p_propose = sub.add_parser("propose", help="Propose a kanban backlog task")
    p_propose.add_argument("--from", dest="from_", required=True, help="Sender agent_id (must be a registered manifest agent)")
    p_propose.add_argument("--project", required=True, help="Target workspace/<project> dirname (kanban board id)")
    p_propose.add_argument("--subject", required=True, help="One-line task text")
    p_propose.add_argument("--body", default="", help="Optional rationale/context")

    args = parser.parse_args()
    if args.command == "send":
        sys.exit(cmd_send(args))
    elif args.command == "validate":
        sys.exit(cmd_validate(args))
    elif args.command == "list":
        sys.exit(cmd_list(args))
    elif args.command == "propose":
        sys.exit(cmd_propose(args))


if __name__ == "__main__":
    main()
