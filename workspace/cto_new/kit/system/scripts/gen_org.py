from pathlib import Path
#!/usr/bin/env python3
"""
gen_org.py — generate ORG.md from system/manifest.json.

The org chart is *data*: every agent carries the frozen schema fields
(category, division, reports_to, persona, invoke) in the manifest, written by
sync_workspace.py from each project's PROJECT.yaml. This script renders that data
into a single human-readable ORG.md at the OS root. It is deterministic — the
same manifest always produces a byte-identical ORG.md — so a drift check
(`--check`) can tell when the file on disk has fallen out of sync.

Sections:
  1. Org chart grouped category -> division -> agent (persona + reporting line).
  2. Persona roster table.
  3. Automations inventory (every manifest automation block).

Usage:
  gen_org.py            regenerate ORG.md
  gen_org.py --check    exit non-zero if ORG.md on disk != regeneration

Idempotent. Exits 0 on success, non-zero on error or (in --check mode) drift.
"""

import json
import os
import sys
import datetime

ROOT = os.environ.get("OS_ROOT", str(Path(__file__).parent.parent.parent))
MANIFEST_PATH = os.path.join(ROOT, "system", "manifest.json")
ORG_PATH = os.path.join(ROOT, "ORG.md")
LOG_PATH = os.path.join(ROOT, "system", "logs", "gen_org.log")

REGEN_CMD = "python3 system/scripts/gen_org.py"

# Frozen org-chart field defaults (must match sync_workspace.apply_org_fields).
DEFAULT_CATEGORY = "home"
DEFAULT_REPORTS_TO = "board"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
_LOG_FH = None


def _ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg, level="INFO"):
    line = "[{ts}] [{lvl}] [gen_org] {msg}".format(ts=_ts(), lvl=level, msg=msg)
    if _LOG_FH is not None:
        _LOG_FH.write(line + "\n")
        _LOG_FH.flush()
    else:
        print(line)


def _open_log():
    global _LOG_FH
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        _LOG_FH = open(LOG_PATH, "a")
    except OSError:
        _LOG_FH = None


# ---------------------------------------------------------------------------
# Manifest -> normalized agent records
# ---------------------------------------------------------------------------
def load_manifest():
    with open(MANIFEST_PATH) as fh:
        return json.load(fh)


def normalize_agents(manifest):
    """
    Return a list of (agent_id, record) with the five org fields resolved to
    concrete values (defaults filled) plus persona/invoke/automation echoed for
    rendering. Deterministic ordering is applied by the callers that group.
    """
    agents = manifest.get("agents", {})
    out = []
    for agent_id in sorted(agents):
        entry = agents[agent_id] or {}
        rec = {
            "agent_id": agent_id,
            "name": entry.get("name") or agent_id,
            "category": entry.get("category") or DEFAULT_CATEGORY,
            "division": entry.get("division"),
            "reports_to": entry.get("reports_to") or DEFAULT_REPORTS_TO,
            "persona": entry.get("persona") or entry.get("name") or agent_id,
            "invoke": entry.get("invoke"),
            "automation": entry.get("automation"),
            "status": entry.get("status") or "active",
        }
        out.append((agent_id, rec))
    return out


def _invoke_str(invoke):
    """Render an invoke object as a short human string."""
    if not invoke:
        return "—"
    if isinstance(invoke, dict):
        if invoke.get("script"):
            return "script: {0}".format(invoke["script"])
        if invoke.get("prompt"):
            return "prompt: {0}".format(invoke["prompt"])
        # Deterministic fallback: sorted key: value pairs.
        return ", ".join(
            "{0}: {1}".format(k, invoke[k]) for k in sorted(invoke)
        ) or "—"
    return str(invoke)


def _division_key(division):
    """Group key for a possibly-null division; unassigned sorts last."""
    return division if division else "(unassigned)"


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def render(manifest):
    records = normalize_agents(manifest)

    lines = []
    a = lines.append

    # --- Header ---------------------------------------------------------
    a("<!--")
    a("  GENERATED FILE — DO NOT HAND-EDIT.")
    a("  Source of truth: system/manifest.json (org fields written by sync_workspace.py).")
    a("  Regenerate with: {0}".format(REGEN_CMD))
    a("  Drift check:     {0} --check".format(REGEN_CMD))
    a("-->")
    a("")
    a("# ORG.md — Agentic OS Organization Chart")
    a("")
    a("Generated from `system/manifest.json`. The org chart is data: each agent's")
    a("`category`, `division`, `reports_to`, `persona`, and `invoke` fields live in")
    a("the manifest and are rendered here. Do not hand-edit this file — run")
    a("`{0}` instead.".format(REGEN_CMD))
    a("")

    # --- 1. Org chart ---------------------------------------------------
    a("## 1. Org Chart")
    a("")
    categories = sorted({r["category"] for _, r in records})
    for category in categories:
        cat_records = [r for _, r in records if r["category"] == category]
        a("### {0}".format(category))
        a("")
        divisions = sorted(
            {_division_key(r["division"]) for r in cat_records}
        )
        for division in divisions:
            div_records = [
                r for r in cat_records if _division_key(r["division"]) == division
            ]
            a("- **{0}**".format(division))
            for r in sorted(div_records, key=lambda x: x["agent_id"]):
                status = "" if r["status"] == "active" else " _({0})_".format(r["status"])
                a(
                    "  - `{aid}` — {persona} → reports to `{rep}`{status}".format(
                        aid=r["agent_id"],
                        persona=r["persona"],
                        rep=r["reports_to"],
                        status=status,
                    )
                )
            a("")

    # --- 2. Persona roster ---------------------------------------------
    a("## 2. Persona Roster")
    a("")
    a("| Persona | Agent ID | Category | Division | Reports To |")
    a("|---|---|---|---|---|")
    for _, r in sorted(records, key=lambda x: x[0]):
        a(
            "| {persona} | `{aid}` | {cat} | {div} | `{rep}` |".format(
                persona=r["persona"],
                aid=r["agent_id"],
                cat=r["category"],
                div=r["division"] or "(unassigned)",
                rep=r["reports_to"],
            )
        )
    a("")

    # --- 3. Automations inventory --------------------------------------
    a("## 3. Automations Inventory")
    a("")
    automated = [
        (aid, r) for aid, r in records if r.get("automation")
    ]
    if not automated:
        a("_No scheduled automations registered._")
        a("")
    else:
        a("| Agent ID | Division | Script | Schedule |")
        a("|---|---|---|---|")
        for aid, r in sorted(automated, key=lambda x: x[0]):
            auto = r["automation"] or {}
            a(
                "| `{aid}` | {div} | `{script}` | `{sched}` |".format(
                    aid=aid,
                    div=r["division"] or "(unassigned)",
                    script=auto.get("script") or "—",
                    sched=auto.get("schedule") or "—",
                )
            )
        a("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def generate():
    manifest = load_manifest()
    return render(manifest)


def main(argv):
    check_mode = "--check" in argv[1:]
    _open_log()

    try:
        content = generate()
    except (OSError, ValueError) as exc:
        log("failed to generate ORG.md: {0}".format(exc), "ERROR")
        return 2

    if check_mode:
        try:
            with open(ORG_PATH) as fh:
                on_disk = fh.read()
        except OSError:
            on_disk = None
        if on_disk == content:
            log("check: ORG.md is in sync")
            return 0
        log("check: ORG.md is OUT OF SYNC — regenerate with '{0}'".format(REGEN_CMD),
            "ERROR")
        return 1

    tmp = ORG_PATH + ".tmp"
    with open(tmp, "w") as fh:
        fh.write(content)
    os.replace(tmp, ORG_PATH)
    log("ORG.md written: {0}".format(ORG_PATH))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
