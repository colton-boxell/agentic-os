#!/usr/bin/env python3
"""
consult_router.py — RFC consultation router for the Agentic OS file bus.

Takes an RFC JSON file (type: rfc, to: "_open"), queries the existing FTS5 vector
index for top-3 semantically-adjacent agents, adds mandatory reviewers from
reviewer_matrix.yaml, then delivers inbox copies to all selected agents.

No LLM calls. Uses ingest_vectors.py's SQLite FTS5 index.

Usage:
  python3 consult_router.py <rfc_file.json>
  python3 consult_router.py <rfc_file.json> --dry-run

Coverage note: routing quality depends on FTS5 index freshness. If an agent's
SOUL/LEARNINGS haven't been indexed, they won't appear in results. Run
ingest_vectors.py to refresh. Thin coverage is logged (best-effort + noted).

Logs to system/logs/bus.log (structured, same format as bus.py).
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

import yaml

_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
_BUS_DIR = _OS_ROOT / "system" / "bus"
_SCHEMA_PATH = _BUS_DIR / "schema.json"
_MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
_VECTORS_DB = _OS_ROOT / "memory" / "vectors" / "index.db"
_REVIEWER_MATRIX = _BUS_DIR / "reviewer_matrix.yaml"
_LOG_PATH = _OS_ROOT / "system" / "logs" / "bus.log"

_SCRIPT_DIR = Path(__file__).parent


def _reload_paths():
    """Called by tests after setting OS_ROOT env var."""
    global _OS_ROOT, _BUS_DIR, _SCHEMA_PATH, _MANIFEST_PATH, _VECTORS_DB, _REVIEWER_MATRIX, _LOG_PATH
    _OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
    _BUS_DIR = _OS_ROOT / "system" / "bus"
    _SCHEMA_PATH = _BUS_DIR / "schema.json"
    _MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
    _VECTORS_DB = _OS_ROOT / "memory" / "vectors" / "index.db"
    _REVIEWER_MATRIX = _BUS_DIR / "reviewer_matrix.yaml"
    _LOG_PATH = _OS_ROOT / "system" / "logs" / "bus.log"


# ---------------------------------------------------------------------------
# Logging (same format as bus.py)
# ---------------------------------------------------------------------------

def _log(action: str, outcome: str, detail: str = "") -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(ZoneInfo("America/Edmonton")).isoformat()
    line = f"{ts}\tagent=consult_router\taction={action}\toutcome={outcome}"
    if detail:
        line += f"\tdetail={detail}"
    with _LOG_PATH.open("a") as f:
        f.write(line + "\n")


# ---------------------------------------------------------------------------
# Manifest helpers
# ---------------------------------------------------------------------------

def _load_manifest() -> dict:
    return json.loads(_MANIFEST_PATH.read_text())


def _get_agent_division(agent_id: str, manifest: dict) -> str | None:
    """Return the division of an agent, or None if unset."""
    entry = manifest.get("agents", {}).get(agent_id, {})
    return entry.get("division")


def _get_division_lead(division: str, manifest: dict) -> str | None:
    """
    Find the division lead: the agent whose division matches and who either
    has reports_to=='board' (top of division) or whose agent_id ends in '.lead'
    or '.counsel' (common convention). Falls back to first agent in division.
    """
    agents = manifest.get("agents", {})
    matches = [aid for aid, cfg in agents.items() if cfg.get("division") == division]
    if not matches:
        return None
    # Prefer explicit lead markers
    for candidate in matches:
        if candidate.endswith(".lead") or candidate.endswith(".counsel"):
            return candidate
    # Prefer one that reports to board
    for candidate in matches:
        if agents[candidate].get("reports_to") == "board":
            return candidate
    return matches[0]


# ---------------------------------------------------------------------------
# FTS5 query
# ---------------------------------------------------------------------------

def _build_fts_query(text: str) -> str:
    """
    Build an FTS5 match query from RFC subject+body.
    Extract meaningful tokens (len>=4), deduplicate, limit to 20 terms.
    Returns space-separated OR query suitable for FTS5 MATCH.
    """
    # Strip punctuation, split on whitespace
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{3,}", text)
    seen = set()
    unique = []
    stop = {"that", "this", "with", "from", "they", "have", "been", "will",
            "their", "would", "could", "should", "about", "which", "when",
            "what", "into", "more", "also", "some", "such", "than", "then"}
    for t in tokens:
        tl = t.lower()
        if tl not in seen and tl not in stop:
            seen.add(tl)
            unique.append(tl)
        if len(unique) >= 20:
            break
    # FTS5 double-quoting forces phrase matching and neutralises hyphens/underscores as operators
    return " OR ".join(f'"{t}"' for t in unique) if unique else '"reliability"'


def _query_fts5(query_text: str, exclude_agent: str | None = None, top_n: int = 3) -> list[str]:
    """
    Query the FTS5 index; return up to top_n distinct agent_ids ranked by score,
    excluding exclude_agent (the RFC poster).
    Returns empty list if index is missing or query fails — caller logs and continues.
    """
    if not _VECTORS_DB.exists():
        return []
    try:
        conn = sqlite3.connect(str(_VECTORS_DB))
        fts_q = _build_fts_query(query_text)
        rows = conn.execute(
            """
            SELECT agent_id, SUM(1) as hits
            FROM docs
            WHERE docs MATCH ?
            GROUP BY agent_id
            ORDER BY hits DESC
            LIMIT 50
            """,
            (fts_q,),
        ).fetchall()
        conn.close()
    except Exception as e:
        _log("fts_query", "warn", f"sqlite_fts_failed query='{fts_q[:80]}' error={e}")
        return []

    seen: set[str] = set()
    result: list[str] = []
    for agent_id, _hits in rows:
        if not agent_id:
            continue
        if agent_id == exclude_agent:
            continue
        if agent_id not in seen:
            seen.add(agent_id)
            result.append(agent_id)
        if len(result) >= top_n:
            break
    return result


# ---------------------------------------------------------------------------
# Mandatory reviewers
# ---------------------------------------------------------------------------

def _load_reviewer_matrix() -> list[dict]:
    """Load reviewer_matrix.yaml; return list of rule dicts."""
    if not _REVIEWER_MATRIX.exists():
        _log("reviewer_matrix", "warn", "file_missing — no mandatory reviewers added")
        return []
    raw = yaml.safe_load(_REVIEWER_MATRIX.read_text())
    return raw.get("mandatory_reviewers", [])


def _get_mandatory_reviewers(rfc: dict, manifest: dict) -> list[str]:
    """
    Apply reviewer_matrix rules deterministically against RFC subject+body.
    Resolves __division_lead__ at runtime from the sender's manifest entry.
    Returns deduplicated list of mandatory reviewer agent_ids.
    """
    combined = f"{rfc.get('subject', '')} {rfc.get('body', '')}".lower()
    rules = _load_reviewer_matrix()
    reviewers: list[str] = []

    sender_division = _get_agent_division(rfc.get("from", ""), manifest)

    for rule in rules:
        reviewer_id = rule.get("reviewer_id", "")
        trigger = rule.get("trigger", [])

        if reviewer_id == "__division_lead__":
            # Resolve to actual division lead
            if sender_division:
                lead = _get_division_lead(sender_division, manifest)
                if lead and lead not in reviewers:
                    reviewers.append(lead)
            continue

        should_add = False
        if trigger == "always":
            should_add = True
        elif isinstance(trigger, list):
            for kw in trigger:
                if kw.lower() in combined:
                    should_add = True
                    break

        if should_add and reviewer_id not in reviewers:
            reviewers.append(reviewer_id)

    return reviewers


# ---------------------------------------------------------------------------
# Inbox delivery (reuse bus.py path logic directly)
# ---------------------------------------------------------------------------

def _inbox_path(agent_id: str) -> Path:
    if agent_id == "_open":
        return _BUS_DIR / "_open"
    return _BUS_DIR / agent_id / "inbox"


def _processed_path(agent_id: str) -> Path:
    return _BUS_DIR / agent_id / "processed"


def _ensure_agent_dirs(agent_id: str) -> None:
    if agent_id == "_open":
        (_BUS_DIR / "_open").mkdir(parents=True, exist_ok=True)
        return
    _inbox_path(agent_id).mkdir(parents=True, exist_ok=True)
    _processed_path(agent_id).mkdir(parents=True, exist_ok=True)


def _deliver_copy(rfc: dict, recipient: str, dry_run: bool = False) -> bool:
    """
    Deliver a copy of the RFC to recipient's inbox. The copy keeps the original
    RFC payload (type: rfc, id, ts, thread, etc.) intact — recipients see the
    real RFC, not a wrapper. Returns True on success.
    """
    _ensure_agent_dirs(recipient)
    dest_dir = _inbox_path(recipient)
    ts_safe = rfc["ts"].replace(":", "").replace("+", "p").replace("-", "").replace("T", "T")
    filename = f"{ts_safe}-{rfc['id']}.json"
    dest = dest_dir / filename

    if dry_run:
        print(f"  DRY-RUN: would deliver {filename} → {dest_dir}")
        return True

    fd, tmp = tempfile.mkstemp(dir=str(dest_dir), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(rfc, f, indent=2)
            f.write("\n")
        os.rename(tmp, str(dest))
    except Exception as e:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        _log("deliver", "error", f"write_failed={e} recipient={recipient} id={rfc.get('id')}")
        return False

    _log("deliver", "ok", f"id={rfc['id']} recipient={recipient} dest={dest}")
    return True


# ---------------------------------------------------------------------------
# Main router logic
# ---------------------------------------------------------------------------

def route_rfc(rfc_path: Path, dry_run: bool = False) -> int:
    """
    Route an RFC file. Returns 0 on success, 1 on error.
    """
    if not rfc_path.exists():
        print(f"ERROR: file not found: {rfc_path}", file=sys.stderr)
        _log("route", "error", f"file_not_found={rfc_path}")
        return 1

    try:
        rfc = json.loads(rfc_path.read_text())
    except json.JSONDecodeError as e:
        print(f"ERROR: invalid JSON: {e}", file=sys.stderr)
        _log("route", "error", f"invalid_json={rfc_path} err={e}")
        return 1

    if rfc.get("type") != "rfc":
        print(f"ERROR: message type is {rfc.get('type')!r}, expected 'rfc'", file=sys.stderr)
        _log("route", "rejected", f"wrong_type={rfc.get('type')} id={rfc.get('id')}")
        return 1

    if rfc.get("to") != "_open":
        print(f"ERROR: 'to' field is {rfc.get('to')!r}, RFC must be addressed to '_open'",
              file=sys.stderr)
        _log("route", "rejected", f"wrong_to={rfc.get('to')} id={rfc.get('id')}")
        return 1

    manifest = {}
    try:
        manifest = _load_manifest()
    except Exception as e:
        _log("route", "warn", f"manifest_load_failed={e} — proceeding without division resolution")

    sender = rfc.get("from", "")
    rfc_text = f"{rfc.get('subject', '')} {rfc.get('body', '')}"

    # --- FTS5 top-3 semantic matches (excluding sender) ---
    sender_division = _get_agent_division(sender, manifest)
    semantic_matches = _query_fts5(rfc_text, exclude_agent=sender, top_n=3)

    # Check index coverage — warn if thin
    all_agents = set(manifest.get("agents", {}).keys())
    if _VECTORS_DB.exists():
        try:
            conn = sqlite3.connect(str(_VECTORS_DB))
            indexed_agents = {row[0] for row in conn.execute(
                "SELECT DISTINCT agent_id FROM docs WHERE agent_id != ''"
            ).fetchall()}
            conn.close()
        except Exception:
            indexed_agents = set()
        unindexed = all_agents - indexed_agents
        if unindexed:
            _log("route", "warn",
                 f"fts_coverage_thin — {len(unindexed)} agents not indexed: {sorted(unindexed)[:5]}")
    else:
        _log("route", "warn", "fts_index_missing — no semantic routing available; mandatory reviewers only")

    # --- Mandatory reviewers ---
    mandatory = _get_mandatory_reviewers(rfc, manifest)

    # --- Final recipient list (dedup, no self-sends) ---
    all_recipients: list[str] = []
    seen: set[str] = set()
    for r in semantic_matches + mandatory:
        if r and r != sender and r not in seen:
            seen.add(r)
            all_recipients.append(r)

    rfc_id = rfc.get("id", "unknown")
    print(f"RFC {rfc_id!r}: routing to {len(all_recipients)} recipients")
    print(f"  semantic matches (top-3 excl. sender [{sender}]): {semantic_matches}")
    print(f"  mandatory reviewers: {mandatory}")
    print(f"  final recipients: {all_recipients}")

    _log("route", "start",
         f"id={rfc_id} sender={sender} semantic={semantic_matches} mandatory={mandatory}")

    errors = 0
    for recipient in all_recipients:
        ok = _deliver_copy(rfc, recipient, dry_run=dry_run)
        if not ok:
            errors += 1

    if errors:
        _log("route", "partial", f"id={rfc_id} errors={errors}/{len(all_recipients)}")
        return 1

    _log("route", "ok",
         f"id={rfc_id} delivered_to={all_recipients} dry_run={dry_run}")
    print(f"ROUTED: {rfc_id} → {all_recipients}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Route an RFC from system/bus/_open/ to relevant agent inboxes"
    )
    parser.add_argument("rfc_file", help="Path to the RFC JSON file in system/bus/_open/")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print routing plan without writing to inboxes")
    args = parser.parse_args()
    return route_rfc(Path(args.rfc_file), dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
