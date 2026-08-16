#!/usr/bin/env python3
"""
crm.py — pipeline CRM for the Agentic OS.

One append-only ledger (data/crm/pipeline.jsonl), not six separate CRMs. A deal
is one record that six departments stamp as it advances through the business
flow: sales -> secops -> legal -> engineering -> devops -> finance.

Each ledger line is a full snapshot of the deal at that transition (static
fields like lead_id/product_type/estimated_value/assignee carry forward from
the previous line), so the deal's current state is just its latest line.

Commands:
  crm.py open <lead_id> --agent <agent_id> [--product-type ...] [--estimated-value ...] [--assignee ...]
  crm.py advance <deal_id> --stage <stage> --agent <agent_id> [--ref ...] [--notes ...]
  crm.py report

Schema: system/schemas/deal.json (stage/owner_division enums)
Ledger: data/crm/pipeline.jsonl (append-only)
Report: data/crm/pipeline.md (stage counts + aging)
Logs to system/logs/crm.log (structured, matches bus.py's format).

Follows sync_workspace.py/bus.py/system_medic.py conventions: flock in
system/locks/, atomic tmp+os.replace writes, agent_id validated against
manifest['agents'].
"""

import argparse
import fcntl
import json
import os
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")
_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
_MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
_LEDGER_PATH = _OS_ROOT / "data" / "crm" / "pipeline.jsonl"
_REPORT_PATH = _OS_ROOT / "data" / "crm" / "pipeline.md"
_LOG_PATH = _OS_ROOT / "system" / "logs" / "crm.log"
_LOCK_PATH = _OS_ROOT / "system" / "locks" / "crm.lock"

# Forward-only stage order. "lost" is terminal, reachable from any non-terminal stage.
STAGE_ORDER = ["lead", "cleared", "compliant", "specced", "built", "deployed", "earning"]
TERMINAL_STAGES = {"earning", "lost"}

STAGE_DIVISION = {
    "lead": "sales",
    "cleared": "secops",
    "compliant": "legal",
    "specced": "engineering",
    "built": "engineering",
    "deployed": "devops",
    "earning": "finance",
}


def _log(action: str, outcome: str, detail: str = "") -> None:
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(_EDMONTON).isoformat()
    line = f"{ts}\tagent=crm\taction={action}\toutcome={outcome}"
    if detail:
        line += f"\tdetail={detail}"
    with _LOG_PATH.open("a") as f:
        f.write(line + "\n")


def _load_manifest() -> dict:
    with open(_MANIFEST_PATH) as fh:
        return json.load(fh)


def _known_agent_ids(manifest: dict) -> set:
    return set(manifest.get("agents", {}).keys())


def _atomic_append(path: Path, line: str) -> None:
    """Append one line, atomically w.r.t. concurrent readers (lock held by caller)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(line + "\n")


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, str(path))
    except Exception:
        os.unlink(tmp)
        raise


def _read_ledger() -> list:
    if not _LEDGER_PATH.exists():
        return []
    lines = []
    with open(_LEDGER_PATH) as fh:
        for raw in fh:
            raw = raw.strip()
            if raw:
                lines.append(json.loads(raw))
    return lines


def _latest_states(lines: list) -> dict:
    """Reduce the ledger to the latest line per deal_id."""
    latest = {}
    for line in lines:
        latest[line["deal_id"]] = line
    return latest


def cmd_open(args) -> int:
    manifest = _load_manifest()
    known = _known_agent_ids(manifest)
    agent_id = args.agent
    if agent_id not in known:
        print(f"REJECTED: unknown agent_id: {agent_id!r} (not in manifest)", file=sys.stderr)
        _log("open", "rejected", f"unknown_agent={agent_id}")
        return 1

    deal_id = f"deal-{args.lead_id}-{int(time.time())}-{uuid.uuid4().hex[:6]}"
    now = datetime.now(_EDMONTON).isoformat()
    record = {
        "deal_id": deal_id,
        "lead_id": args.lead_id,
        "product_type": args.product_type,
        "estimated_value": args.estimated_value,
        "assignee": args.assignee or agent_id,
        "stage": "lead",
        "from_stage": None,
        "owner_division": STAGE_DIVISION["lead"],
        "agent_id": agent_id,
        "ts": now,
        "ref": args.ref,
        "notes": args.notes,
    }

    _LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_LOCK_PATH, "w") as lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        _atomic_append(_LEDGER_PATH, json.dumps(record))

    _log("open", "ok", f"deal_id={deal_id} lead_id={args.lead_id} agent={agent_id}")
    print(f"OPENED: {deal_id}")
    return 0


def cmd_advance(args) -> int:
    manifest = _load_manifest()
    known = _known_agent_ids(manifest)
    agent_id = args.agent
    if agent_id not in known:
        print(f"REJECTED: unknown agent_id: {agent_id!r} (not in manifest)", file=sys.stderr)
        _log("advance", "rejected", f"unknown_agent={agent_id}")
        return 1

    new_stage = args.stage
    if new_stage not in STAGE_ORDER and new_stage != "lost":
        print(f"REJECTED: unknown stage: {new_stage!r}", file=sys.stderr)
        _log("advance", "rejected", f"unknown_stage={new_stage}")
        return 1

    lines = _read_ledger()
    latest = _latest_states(lines)
    current = latest.get(args.deal_id)
    if current is None:
        print(f"REJECTED: unknown deal_id: {args.deal_id!r}", file=sys.stderr)
        _log("advance", "rejected", f"unknown_deal={args.deal_id}")
        return 1

    current_stage = current["stage"]
    if current_stage in TERMINAL_STAGES:
        print(f"REJECTED: deal {args.deal_id!r} is already in terminal stage {current_stage!r}", file=sys.stderr)
        _log("advance", "rejected", f"already_terminal={current_stage} deal={args.deal_id}")
        return 1

    if new_stage != "lost":
        cur_idx = STAGE_ORDER.index(current_stage)
        new_idx = STAGE_ORDER.index(new_stage)
        if new_idx != cur_idx + 1:
            print(
                f"REJECTED: out-of-order stage jump {current_stage!r} -> {new_stage!r} "
                "(stages advance one at a time, in order; 'lost' is the only exception)",
                file=sys.stderr,
            )
            _log("advance", "rejected", f"out_of_order={current_stage}->{new_stage} deal={args.deal_id}")
            return 1

    owner_division = current["owner_division"] if new_stage == "lost" else STAGE_DIVISION[new_stage]
    now = datetime.now(_EDMONTON).isoformat()
    record = {
        "deal_id": args.deal_id,
        "lead_id": current["lead_id"],
        "product_type": current.get("product_type"),
        "estimated_value": current.get("estimated_value"),
        "assignee": current.get("assignee"),
        "stage": new_stage,
        "from_stage": current_stage,
        "owner_division": owner_division,
        "agent_id": agent_id,
        "ts": now,
        "ref": args.ref,
        "notes": args.notes,
    }

    _LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(_LOCK_PATH, "w") as lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        _atomic_append(_LEDGER_PATH, json.dumps(record))

    _log("advance", "ok", f"deal_id={args.deal_id} {current_stage}->{new_stage} agent={agent_id}")
    print(f"ADVANCED: {args.deal_id} {current_stage} -> {new_stage}")

    # Terminal finance hook: reaching "earning" with --amount logs a row in
    # data/finance/revenue_ledger.csv via the existing ledger.py CLI.
    if new_stage == "earning" and args.amount:
        import subprocess

        ledger_py = _OS_ROOT / "workspace" / "platform_accounting" / "scripts" / "ledger.py"
        cmd = [
            sys.executable, str(ledger_py), "record-revenue",
            "--stream", args.stream or "products",
            "--amount", str(args.amount),
            "--source", args.deal_id,
            "--status", "expected",
            "--allocation", "retained",
            "--note", f"crm deal {args.deal_id}",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"WARN: ledger.py record-revenue failed: {result.stderr.strip()}", file=sys.stderr)
            _log("advance", "ledger_error", f"deal_id={args.deal_id} err={result.stderr.strip()[:200]}")
        else:
            _log("advance", "ledger_ok", f"deal_id={args.deal_id} amount={args.amount}")

    return 0


def cmd_report(args) -> int:
    lines = _read_ledger()
    latest = _latest_states(lines)
    first_ts = {}
    for line in lines:
        first_ts.setdefault(line["deal_id"], line["ts"])

    by_stage = {}
    for deal_id, state in latest.items():
        by_stage.setdefault(state["stage"], []).append((deal_id, state))

    now = datetime.now(_EDMONTON)
    out = ["# CRM Pipeline Report", "", f"_Generated {now.isoformat()}_", ""]
    out.append("| stage | count |")
    out.append("|---|---|")
    all_stages = STAGE_ORDER + ["lost"]
    for stage in all_stages:
        out.append(f"| {stage} | {len(by_stage.get(stage, []))} |")
    out.append("")

    for stage in all_stages:
        deals = by_stage.get(stage, [])
        if not deals:
            continue
        out.append(f"## {stage} ({len(deals)})")
        out.append("")
        out.append("| deal_id | lead_id | owner_division | assignee | age |")
        out.append("|---|---|---|---|---|")
        for deal_id, state in deals:
            created = datetime.fromisoformat(first_ts[deal_id])
            age_days = (now - created).total_seconds() / 86400
            out.append(
                f"| {deal_id} | {state['lead_id']} | {state['owner_division']} | "
                f"{state.get('assignee', '')} | {age_days:.1f}d |"
            )
        out.append("")

    text = "\n".join(out) + "\n"
    _atomic_write(_REPORT_PATH, text)
    _log("report", "ok", f"deals={len(latest)} path={_REPORT_PATH}")
    print(text)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Pipeline CRM CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_open = sub.add_parser("open", help="Mint a new deal from a lead")
    p_open.add_argument("lead_id")
    p_open.add_argument("--agent", required=True)
    p_open.add_argument("--product-type", dest="product_type", default=None)
    p_open.add_argument("--estimated-value", dest="estimated_value", default=None)
    p_open.add_argument("--assignee", default=None)
    p_open.add_argument("--ref", default=None)
    p_open.add_argument("--notes", default=None)
    p_open.set_defaults(func=cmd_open)

    p_advance = sub.add_parser("advance", help="Advance a deal to the next stage")
    p_advance.add_argument("deal_id")
    p_advance.add_argument("--stage", required=True)
    p_advance.add_argument("--agent", required=True)
    p_advance.add_argument("--ref", default=None)
    p_advance.add_argument("--notes", default=None)
    p_advance.add_argument("--amount", default=None, help="revenue amount; triggers a ledger.py record-revenue row when --stage earning")
    p_advance.add_argument("--stream", default=None, help="ledger.py stream taxonomy value (default: products)")
    p_advance.set_defaults(func=cmd_advance)

    p_report = sub.add_parser("report", help="Render data/crm/pipeline.md")
    p_report.set_defaults(func=cmd_report)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
