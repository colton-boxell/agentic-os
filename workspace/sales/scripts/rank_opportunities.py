#!/usr/bin/env python3
"""Aggregate handoff opportunities into a ranked brief for human review.

Reads data/sales/handoff/*_opportunity.json, ranks by estimated value
(midpoint of any $ range found), writes data/sales/handoff/ranked_opportunities.md.
Safe to run any time; overwrites the rollup idempotently.
"""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
HANDOFF_DIR = OS_ROOT / "data" / "sales" / "handoff"
OUT_FILE = HANDOFF_DIR / "ranked_opportunities.md"


def value_midpoint(estimated: str) -> float:
    """Parse '$5k-15k ARR' style strings to a sortable midpoint in dollars."""
    nums = []
    for m in re.finditer(r"\$?(\d+(?:\.\d+)?)\s*(k|m)?", estimated or "", re.I):
        n = float(m.group(1))
        unit = (m.group(2) or "").lower()
        n *= {"k": 1_000, "m": 1_000_000}.get(unit, 1)
        nums.append(n)
    return sum(nums) / len(nums) if nums else 0.0


def main() -> int:
    opportunities = []
    for path in sorted(HANDOFF_DIR.glob("*_opportunity.json")):
        try:
            opp = json.load(open(path))
        except (json.JSONDecodeError, OSError):
            continue
        opp["_file"] = path.name
        opp["_value"] = value_midpoint(opp.get("estimated_value") or "")
        opportunities.append(opp)

    opportunities.sort(key=lambda o: o["_value"], reverse=True)

    lines = [
        "# Ranked Opportunities",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"Total: {len(opportunities)}",
        "",
    ]
    if opportunities:
        lines += [
            "| # | Product | Est. value | Recommended action | Assignee | Evidence | Source |",
            "|---|---------|------------|--------------------|----------|----------|--------|",
        ]
        for i, opp in enumerate(opportunities, 1):
            evidence = "; ".join(opp.get("evidence", [])[:2]) or "—"
            lines.append(
                f"| {i} | {opp.get('product_type', '?')} | {opp.get('estimated_value', '?')} "
                f"| {opp.get('recommended_action', '?')} | {opp.get('assignee', '?')} "
                f"| {evidence} | {opp['_file']} |"
            )
    else:
        lines.append("_No opportunities on file yet._")

    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text("\n".join(lines) + "\n")
    print(f"{len(opportunities)} opportunities ranked -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
