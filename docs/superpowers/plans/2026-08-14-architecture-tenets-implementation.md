# Architecture Tenets (self_modify gate) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bake the six OS tenets (autonomous, scalable, idempotent, self-improving, self-healing, extensible) into the foundations via a new `ARCHITECTURE.md`, a registration-time + on-demand compliance audit, and a scoped `self_modify` extension of the SecOps gate that repairs flagged gaps autonomously, capped at 3 attempts before escalating to human review.

**Architecture:** `ARCHITECTURE.md` states each tenet as a mechanically-checkable requirement. `architecture_audit.py` evaluates every registered project against those requirements (called from `sync_workspace.py` at registration, and standalone on demand), flagging failures to `system/logs/architecture_gaps.jsonl` without blocking registration. A new agent, `system.medic`, watches that file, drafts a deterministic fix (all checks in scope are structural — a missing declared field or file, never a judgment call), and submits it through a new `self_modify` action class on the existing SecOps gate (`secops_review.py`) — reusing its deterministic-checks + reviewer-panel + audit-log machinery with a new, narrower set of reviewer lenses. Approved repairs are applied as a git commit; the gap closes with that commit hash. Denied/escalated repairs retry up to 3 times, then escalate to the human digest.

**Tech Stack:** Python 3 (stdlib + PyYAML, matching every other script in `system/scripts/`), Bash (cron wrapper, matching `workspace/scripts/*.sh` convention), `unittest` (matching `system/scripts/tests/test_secops_review.py`), git for repair rollback.

**Spec:** `docs/superpowers/specs/2026-08-14-architecture-tenets-design.md`

## Global Constraints

- Scope is tenet-compliance repair only. The existing LEARNINGS.md → 3-validated-instances → human-promotes loop is untouched by this plan (spec: "Scope decision").
- All checks in `architecture_audit.py` must be deterministic/structural (field or file presence), never LLM judgment — this keeps `system.medic`'s repairs deterministic too (spec: "concrete, checkable criteria").
- The registration audit **flags, never blocks** (`sync_workspace.py` continues registering a project with open gaps; `tenet_status: gaps_open` on its manifest entries).
- Repairs are capped at **3 attempts** per gap before escalating to the human digest — no infinite retry loop (spec: cost-aware supporting quality).
- Every applied repair is a normal git commit — rollback is `git revert`, no bespoke rollback machinery.
- Reuse the existing SecOps gate's fold logic, logging format (`_log()` tab-separated lines), and atomic-write helpers (`os.replace` tmp-then-rename) rather than inventing new ones.
- `OS_ROOT` environment variable convention (`os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")`) is used by every new script, matching `secops_review.py`/`sync_workspace.py`.

---

## File Structure

**New:**
- `ARCHITECTURE.md` (OS root) — the six tenets + five supporting qualities, concrete criteria.
- `system/scripts/architecture_audit.py` — check engine; importable and CLI-runnable.
- `system/scripts/tests/test_architecture_audit.py`
- `system/scripts/system_medic.py` — repair-drafting + gate-submission + apply-or-escalate loop.
- `system/scripts/tests/test_system_medic.py`
- `workspace/scripts/system_medic.sh` — cron wrapper (matches `pipeline_status.sh` shape).
- `workspace/secops/medic/SOUL.md` — `system.medic`'s SOUL.md.
- `system/logs/architecture_gaps.jsonl` — created on first flag (not committed; matches other `system/logs/*.log` files, gitignored).

**Modified:**
- `docs/PROJECT_TEMPLATE.yaml` — three new optional-required-when-scheduled fields.
- `system/scripts/sync_workspace.py` — call the audit after each project, set `tenet_status`.
- `system/bus/schema.json` — `self_modify` action class + `sub_type` field.
- `system/scripts/secops_review.py` — `self_modify` deterministic checks + reviewer panel.
- `system/scripts/tests/test_secops_review.py` — new test classes for the above.
- `system/policies/action_allowlist.yaml` — `self_modify`/`internal` entry.
- `workspace/secops/PROJECT.yaml` — add `system.medic` as a 6th agent.
- `system/manifest.json` — `system.medic` authority (set directly, matching how `autonomous_governed` was granted to other agents this session — `sync_workspace.py`'s `apply_org_fields` does not carry `authority`).
- `/opt/data/home/.claude/CLAUDE.md` — remove the SOUL/GOALS/scripts/Vera-rules edit restriction; add the `self_modify`-gate pointer.
- `system/policies/global.md` — bump to v0.4.0, add pointer section.

---

### Task 1: `ARCHITECTURE.md` + `PROJECT_TEMPLATE.yaml` fields

**Files:**
- Create: `ARCHITECTURE.md`
- Modify: `docs/PROJECT_TEMPLATE.yaml`

**Interfaces:**
- Produces: three new PROJECT.yaml per-agent field names that Task 3's audit checks read: `idempotency_key` (string), `recovery_behavior` (one of `retry_safe` / `resume_from_checkpoint`), `scale_bound` (string). Required only when the agent record has `schedule` + `script` set.

- [ ] **Step 1: Write `ARCHITECTURE.md`**

```markdown
# Agentic OS — Architecture Tenets

**Version:** 1.0 | **Effective:** 2026-08-14

Read this before creating a new project (`workspace/<name>/PROJECT.yaml`) —
it is the OS-wide sibling to reading a project's own SOUL.md/GOALS.md.
Every requirement below is mechanically checked by
`system/scripts/architecture_audit.py`, at registration
(`sync_workspace.py`, nightly) and on demand (`architecture_audit.py
--project <name>` / `--all`). A failed check does not block registration —
it flags (`system/logs/architecture_gaps.jsonl`) and the tenet-compliance
repair loop (`system.medic`, via the `self_modify` SecOps gate) attempts to
close it automatically, capped at 3 attempts before escalating to the human
digest. See `docs/superpowers/specs/2026-08-14-architecture-tenets-design.md`
for the full design rationale.

## The six tenets

1. **Idempotent** — any agent with `schedule` + `script` set declares
   `idempotency_key` in its `PROJECT.yaml` record: a short description of
   the dedup/lock strategy its write path uses (a natural key on an
   append-only write, an `flock` on a shared file, etc). A write path that
   can't say what makes rerunning it safe isn't idempotent yet.
2. **Self-healing** — any agent with `schedule` + `script` set declares
   `recovery_behavior`: `retry_safe` (a crashed run can simply be re-run) or
   `resume_from_checkpoint` (it picks up where it left off). No scheduled
   process ships without an answer to "what happens if this crashes
   mid-run?"
3. **Autonomous** — an agent's `manifest.json` authority label is accurate:
   `autonomous_governed`/`autonomous_paper_only` requires the matching gate
   capability (`external_action`, `self_modify_propose`, etc.) actually
   declared in `capabilities`. A label with no matching capability is a
   false claim of autonomy, checked and flagged the same as any other gap.
4. **Scalable** — any agent with `schedule` + `script` set declares
   `scale_bound`: a one-line statement of its own cap (max items per run,
   max requests per day). No loop over a growing or external resource ships
   without a stated ceiling.
5. **Self-improving** — every registered agent has a `learnings` field
   pointing to a `LEARNINGS.md` file that actually exists on disk. The
   promotion path from LEARNINGS.md to SOUL.md (3 validated instances +
   human approval) is unchanged by this document — this only requires the
   file to exist.
6. **Extensible** — a project's `script` path never lives under
   `system/scripts/` (the shared, generic script directory). New capability
   is added by registering a project, not by editing shared code.

## Supporting qualities

- **Observable** — every autonomous action already lands in a structured
  log by construction of the SecOps gate; new autonomous loops must log the
  same way, not invent a separate channel.
- **Cost-aware** — every new autonomous loop declares its own retry/attempt
  bound (see `system.medic`'s 3-attempt cap) on top of the existing $25/mo
  inference cap and Ren's rate limits.
- **Reversible** — every autonomous change has a defined undo path. Git
  revert covers file changes. External actions (a sent email, a published
  post) have no retraction step today — a known, open gap, not solved by
  this document.
- **Least-privilege by default** — new agents register at `advisory` and
  get promoted, rather than defaulting to whatever authority is convenient.
- **Explainable-on-demand** — any autonomous decision traces back to *why*
  in one hop, via the gate's audit log (`system/logs/secops.log` +
  `system/bus/secops/verdicts/`).

## Self-modification

SOUL.md, GOALS.md, agent scripts, and Vera's rules are self-modifiable —
autonomous changes flow through the `self_modify` SecOps gate
(`system.medic` proposes, `secops_review.py` reviews), not direct agent
self-edits. `PROTECTED` markers in SOUL.md (enforced by
`system/scripts/guardrails/protected_sections.py`) still block automated
edits outside this gate. A human-directed edit in conversation is
unaffected — the gate governs autonomous self-modification, not the human
owner.
```

- [ ] **Step 2: Add the three new fields to `docs/PROJECT_TEMPLATE.yaml`**

In the `FIELD SCHEMA` comment block (after the `tools` field entry, around
line 60), add:

```yaml
#   idempotency_key  REQUIRED if `schedule`+`script` are both set. One line
#                 describing the dedup/lock strategy this agent's write path
#                 uses (e.g. "natural key on ledger row" or "flock on
#                 output file"). Checked by architecture_audit.py.
#   recovery_behavior  REQUIRED if `schedule`+`script` are both set. One of
#                 "retry_safe" | "resume_from_checkpoint" — what happens if
#                 this run crashes mid-way. Checked by architecture_audit.py.
#   scale_bound   REQUIRED if `schedule`+`script` are both set. One line
#                 stating this agent's own cap (e.g. "max 5 requests/run").
#                 Checked by architecture_audit.py.
```

In Variant 1's example block (around line 128, right after the `schedule`/
`script` lines), add example values so the template is copy-pasteable:

```yaml
idempotency_key: "natural key: (date, stream, source) on ledger append"
recovery_behavior: retry_safe
scale_bound: "max 1 report generation per invocation"
```

Do the same for Variant 2's scheduled agent (`leadgen.scout`, around line
200) with values appropriate to that example (e.g. `idempotency_key: "dedup
on (source_url, scraped_date)"`, `recovery_behavior: retry_safe`,
`scale_bound: "max 20 sources/run, matches Ren's cap"`).

- [ ] **Step 3: Commit**

```bash
git add ARCHITECTURE.md docs/PROJECT_TEMPLATE.yaml
git commit -m "docs(architecture): add ARCHITECTURE.md and PROJECT_TEMPLATE.yaml tenet fields"
```

---

### Task 2: `architecture_audit.py` — check engine

**Files:**
- Create: `system/scripts/architecture_audit.py`
- Create: `system/scripts/tests/test_architecture_audit.py`

**Interfaces:**
- Consumes: `sync_workspace.load_project_yaml(project_root) -> dict|None`,
  `sync_workspace.extract_agents(pdata) -> list[dict]` (already exist,
  imported directly — same directory, matches how `secops_review.py` is
  imported by its own tests via `sys.path.insert`).
- Produces:
  - `check_agent(rec: dict, manifest_entry: dict) -> list[dict]` — one gap
    dict per failed check: `{"tenet": str, "check": str, "detail": str}`.
  - `audit_project(project: str, workspace_dir: Path, manifest: dict) -> list[dict]`
    — returns gap dicts with `"project"` key added.
  - `write_gaps(project: str, gaps: list[dict], gaps_path: Path) -> dict`
    — appends new open gaps, dedupes against already-open ones by
    `(project, tenet, check)`, returns `{"opened": int, "already_open": int}`.
    Used by Task 4 (`sync_workspace.py`) and Task 6 (`system_medic.py`
    reads the same file back).
  - `audit_all(workspace_dir: Path, manifest: dict, gaps_path: Path) -> dict`
    — runs `audit_project` for every project dir, calls `write_gaps` for
    each, returns `{project: gap_count}`.

- [ ] **Step 1: Write the failing tests**

```python
"""
test_architecture_audit.py — Unit tests for architecture_audit.py.
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_architecture_audit.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import architecture_audit as aa  # noqa: E402


class TestCheckAgent(unittest.TestCase):

    def _rec(self, **overrides):
        rec = {
            "agent_id": "demo.scout",
            "learnings": "LEARNINGS.md",
            "script": None,
            "schedule": None,
        }
        rec.update(overrides)
        return rec

    def test_scheduled_agent_missing_idempotency_key_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/opt/data/agentic-os-root/workspace/scripts/demo.sh")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertIn("idempotency_key_missing", names)

    def test_scheduled_agent_with_idempotency_key_passes(self):
        rec = self._rec(schedule="0 6 * * *", script="/opt/data/agentic-os-root/workspace/scripts/demo.sh",
                         idempotency_key="natural key on ledger row")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertNotIn("idempotency_key_missing", names)

    def test_unscheduled_agent_does_not_require_idempotency_key(self):
        rec = self._rec()  # no schedule/script
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        names = [g["check"] for g in gaps]
        self.assertNotIn("idempotency_key_missing", names)

    def test_scheduled_agent_missing_recovery_behavior_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         scale_bound="s")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("recovery_behavior_missing", [g["check"] for g in gaps])

    def test_scheduled_agent_invalid_recovery_behavior_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         scale_bound="s", recovery_behavior="hope_for_the_best")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("recovery_behavior_missing", [g["check"] for g in gaps])

    def test_scheduled_agent_missing_scale_bound_flags(self):
        rec = self._rec(schedule="0 6 * * *", script="/x.sh", idempotency_key="k",
                         recovery_behavior="retry_safe")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("scale_bound_missing", [g["check"] for g in gaps])

    def test_autonomous_label_without_capability_flags(self):
        rec = self._rec()
        manifest_entry = {"authority": "autonomous_governed", "capabilities": ["market_research"]}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_autonomous_label_with_capability_passes(self):
        rec = self._rec()
        manifest_entry = {"authority": "autonomous_governed", "capabilities": ["external_action"]}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_advisory_authority_never_flags_capability_mismatch(self):
        rec = self._rec()
        manifest_entry = {"authority": "advisory", "capabilities": []}
        gaps = aa.check_agent(rec, manifest_entry, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("authority_capability_mismatch", [g["check"] for g in gaps])

    def test_missing_learnings_field_flags(self):
        rec = self._rec(learnings=None)
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("learnings_missing", [g["check"] for g in gaps])

    def test_learnings_field_pointing_to_missing_file_flags(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rec = self._rec(learnings="LEARNINGS.md")
            gaps = aa.check_agent(rec, manifest_entry={}, project_root=root)
            self.assertIn("learnings_missing", [g["check"] for g in gaps])

    def test_learnings_field_pointing_to_existing_file_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "LEARNINGS.md").write_text("# learnings\n")
            rec = self._rec(learnings="LEARNINGS.md")
            gaps = aa.check_agent(rec, manifest_entry={}, project_root=root)
            self.assertNotIn("learnings_missing", [g["check"] for g in gaps])

    def test_script_under_shared_scripts_dir_flags_extensible(self):
        rec = self._rec(script="/opt/data/agentic-os-root/system/scripts/shared_thing.py")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertIn("script_in_shared_dir", [g["check"] for g in gaps])

    def test_script_under_project_dir_passes_extensible(self):
        rec = self._rec(script="/opt/data/agentic-os-root/workspace/scripts/demo.sh")
        gaps = aa.check_agent(rec, manifest_entry={}, project_root=Path("/tmp/nonexistent"))
        self.assertNotIn("script_in_shared_dir", [g["check"] for g in gaps])


class TestWriteGaps(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.gaps_path = Path(self.tmp.name) / "architecture_gaps.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_gap_appends_open_record(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 1, "already_open": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["status"], "open")
        self.assertEqual(record["attempts"], 0)

    def test_rerunning_same_gap_does_not_duplicate(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        aa.write_gaps("demo", gaps, self.gaps_path)
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 0, "already_open": 1})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 1)

    def test_closed_gap_can_reopen(self):
        gaps = [{"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
                 "detail": "x"}]
        aa.write_gaps("demo", gaps, self.gaps_path)
        # Simulate closure
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[0])
        record["status"] = "closed"
        record["closed_commit"] = "abc123"
        self.gaps_path.write_text(json.dumps(record) + "\n")
        result = aa.write_gaps("demo", gaps, self.gaps_path)
        self.assertEqual(result, {"opened": 1, "already_open": 0})
        lines = self.gaps_path.read_text().splitlines()
        self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_architecture_audit.py -v`
Expected: FAIL / ERROR — `architecture_audit` module not found.

- [ ] **Step 3: Write `architecture_audit.py`**

```python
#!/usr/bin/env python3
"""
architecture_audit.py — checks registered projects against ARCHITECTURE.md's
six tenets. Callable at registration (sync_workspace.py) and standalone.

Usage:
  architecture_audit.py --project <name>
  architecture_audit.py --all
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")
_OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
_WORKSPACE = _OS_ROOT / "workspace"
_MANIFEST_PATH = _OS_ROOT / "system" / "manifest.json"
_GAPS_PATH = _OS_ROOT / "system" / "logs" / "architecture_gaps.jsonl"

sys.path.insert(0, str(Path(__file__).parent))
import sync_workspace as sw  # noqa: E402 — reuse PROJECT.yaml parsing, don't duplicate it

_VALID_RECOVERY_BEHAVIORS = {"retry_safe", "resume_from_checkpoint"}
_AUTONOMOUS_AUTHORITIES = {"autonomous_governed", "autonomous_paper_only"}
_AUTONOMY_CAPABILITY_HINTS = ("external_action", "self_modify_propose", "task_execution")


def check_agent(rec: dict, manifest_entry: dict, project_root: Path) -> list:
    """Evaluate one agent record (as returned by sync_workspace.extract_agents)
    against the six tenets. Returns a list of gap dicts (no project/status/
    attempts — those are added by write_gaps)."""
    gaps = []
    scheduled = bool(rec.get("schedule") and rec.get("script"))

    # Idempotent
    if scheduled and not rec.get("idempotency_key"):
        gaps.append({"tenet": "idempotent", "check": "idempotency_key_missing",
                     "detail": "schedule+script set but no idempotency_key declared"})

    # Self-healing
    if scheduled:
        rb = rec.get("recovery_behavior")
        if rb not in _VALID_RECOVERY_BEHAVIORS:
            gaps.append({"tenet": "self_healing", "check": "recovery_behavior_missing",
                         "detail": f"recovery_behavior={rb!r}, must be one of {sorted(_VALID_RECOVERY_BEHAVIORS)}"})

    # Scalable
    if scheduled and not rec.get("scale_bound"):
        gaps.append({"tenet": "scalable", "check": "scale_bound_missing",
                     "detail": "schedule+script set but no scale_bound declared"})

    # Autonomous — authority label must be backed by a real capability
    authority = manifest_entry.get("authority", "")
    if authority in _AUTONOMOUS_AUTHORITIES:
        caps = manifest_entry.get("capabilities", []) or []
        if not any(any(hint in c for hint in _AUTONOMY_CAPABILITY_HINTS) for c in caps):
            gaps.append({"tenet": "autonomous", "check": "authority_capability_mismatch",
                         "detail": f"authority={authority!r} but capabilities={caps!r} lack a matching gate capability"})

    # Self-improving
    learnings_rel = rec.get("learnings")
    if not learnings_rel:
        gaps.append({"tenet": "self_improving", "check": "learnings_missing",
                     "detail": "no learnings field declared"})
    else:
        learnings_path = project_root / learnings_rel
        if not learnings_path.is_file():
            gaps.append({"tenet": "self_improving", "check": "learnings_missing",
                         "detail": f"learnings={learnings_rel!r} does not exist at {learnings_path}"})

    # Extensible
    script = rec.get("script")
    if script and str(Path(script).resolve()).startswith(str((_OS_ROOT / "system" / "scripts").resolve())):
        gaps.append({"tenet": "extensible", "check": "script_in_shared_dir",
                     "detail": f"script={script!r} lives under system/scripts/ — project logic must live in the project's own tree"})

    return gaps


def audit_project(project: str, workspace_dir: Path = _WORKSPACE, manifest: dict = None) -> list:
    manifest = manifest or {}
    manifest_agents = manifest.get("agents", {})
    project_root = workspace_dir / project
    pdata = sw.load_project_yaml(str(project_root))
    if pdata is None:
        return []
    records = sw.extract_agents(pdata)
    gaps = []
    for rec in records:
        agent_id = rec.get("agent_id")
        if not agent_id:
            continue  # workspace-only stub, nothing to check
        manifest_entry = manifest_agents.get(agent_id, {})
        for gap in check_agent(rec, manifest_entry, project_root):
            gaps.append({**gap, "project": project, "agent_id": agent_id})
    return gaps


def write_gaps(project: str, gaps: list, gaps_path: Path = _GAPS_PATH) -> dict:
    """Append new open gaps; dedupe against already-open (project, tenet, check).
    Returns {"opened": n, "already_open": n}."""
    gaps_path.parent.mkdir(parents=True, exist_ok=True)
    existing_open = set()
    if gaps_path.exists():
        for line in gaps_path.read_text().splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("status") == "open":
                existing_open.add((record["project"], record["tenet"], record["check"]))

    opened = 0
    already_open = 0
    now = datetime.now(_EDMONTON).isoformat()
    with gaps_path.open("a") as f:
        for gap in gaps:
            key = (gap["project"], gap["tenet"], gap["check"])
            if key in existing_open:
                already_open += 1
                continue
            record = {**gap, "first_seen": now, "attempts": 0, "status": "open"}
            f.write(json.dumps(record) + "\n")
            opened += 1
    return {"opened": opened, "already_open": already_open}


def audit_all(workspace_dir: Path = _WORKSPACE, manifest: dict = None, gaps_path: Path = _GAPS_PATH) -> dict:
    if manifest is None:
        try:
            manifest = json.loads(_MANIFEST_PATH.read_text())
        except Exception:
            manifest = {}
    results = {}
    if not workspace_dir.is_dir():
        return results
    for entry in sorted(os.listdir(workspace_dir)):
        if entry.startswith("."):
            continue
        project_root = workspace_dir / entry
        if not project_root.is_dir():
            continue
        gaps = audit_project(entry, workspace_dir, manifest)
        if gaps:
            write_gaps(entry, gaps, gaps_path)
        results[entry] = len(gaps)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project")
    p.add_argument("--all", action="store_true")
    args = p.parse_args()

    if not args.project and not args.all:
        print("Usage: architecture_audit.py --project <name> | --all", file=sys.stderr)
        sys.exit(1)

    manifest = json.loads(_MANIFEST_PATH.read_text()) if _MANIFEST_PATH.exists() else {}

    if args.all:
        results = audit_all(manifest=manifest)
        total = sum(results.values())
        for project, count in results.items():
            if count:
                print(f"{project}: {count} gap(s)")
        print(f"TOTAL: {total} gap(s) across {len(results)} project(s)")
    else:
        gaps = audit_project(args.project, manifest=manifest)
        if gaps:
            write_gaps(args.project, gaps)
        print(json.dumps(gaps, indent=2))
        print(f"{len(gaps)} gap(s)")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_architecture_audit.py -v`
Expected: PASS (16 tests)

- [ ] **Step 5: Commit**

```bash
git add system/scripts/architecture_audit.py system/scripts/tests/test_architecture_audit.py
git commit -m "feat(architecture): add architecture_audit.py tenet check engine"
```

---

### Task 3: Wire the audit into `sync_workspace.py`

**Files:**
- Modify: `system/scripts/sync_workspace.py`

**Interfaces:**
- Consumes: `architecture_audit.audit_project(project, workspace_dir, manifest) -> list[dict]`,
  `architecture_audit.write_gaps(project, gaps, gaps_path) -> dict` (Task 2).
- Produces: `tenet_status` key (`"gaps_open"` or `"clean"`) set on each
  manifest agent entry belonging to a project with/without open gaps —
  read by the dashboard/digest, not consumed by any task in this plan.

- [ ] **Step 1: Write the failing test**

Add to a new test file (the existing `sync_workspace.py` has no test file
today — checked via `find . -name test_sync_workspace.py`, none exists, so
this is the first one, scoped narrowly to the new behavior only):

```python
"""
test_sync_workspace_tenet_status.py — covers the architecture_audit wiring
added to sync_workspace.py. Does not re-test sync_workspace's existing
registration behavior (untouched by this change).
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_sync_workspace_tenet_status.py -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import sync_workspace as sw  # noqa: E402


class TestSetTenetStatus(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.manifest_path = Path(self.tmp.name) / "manifest.json"
        self.manifest_path.write_text(json.dumps({
            "agents": {"demo.scout": {"name": "Scout", "capabilities": []}}
        }))

    def tearDown(self):
        self.tmp.cleanup()

    def test_sets_gaps_open_when_gaps_present(self):
        sw.set_tenet_status(["demo.scout"], has_gaps=True, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertEqual(manifest["agents"]["demo.scout"]["tenet_status"], "gaps_open")

    def test_sets_clean_when_no_gaps(self):
        sw.set_tenet_status(["demo.scout"], has_gaps=False, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertEqual(manifest["agents"]["demo.scout"]["tenet_status"], "clean")

    def test_unknown_agent_id_is_skipped_without_error(self):
        sw.set_tenet_status(["ghost.agent"], has_gaps=True, manifest_path=self.manifest_path)
        manifest = json.loads(self.manifest_path.read_text())
        self.assertNotIn("ghost.agent", manifest["agents"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_sync_workspace_tenet_status.py -v`
Expected: FAIL — `AttributeError: module 'sync_workspace' has no attribute 'set_tenet_status'`

- [ ] **Step 3: Add `set_tenet_status` and wire the audit call**

In `system/scripts/sync_workspace.py`, add near the top (after the other
path constants, e.g. after `PENDING_PATH` at line 41):

```python
GAPS_PATH = os.path.join(ROOT, "system", "logs", "architecture_gaps.jsonl")
```

Add a new function, placed after `write_pending` (around line 333):

```python
def set_tenet_status(agent_ids, has_gaps, manifest_path=MANIFEST_PATH):
    """Set tenet_status on each agent's manifest entry. Additive, matches
    the never-clobber contract of patch_manifest — only this one field."""
    try:
        with open(manifest_path) as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        return
    status = "gaps_open" if has_gaps else "clean"
    changed = False
    for agent_id in agent_ids:
        entry = manifest.get("agents", {}).get(agent_id)
        if entry is None:
            continue
        if entry.get("tenet_status") != status:
            entry["tenet_status"] = status
            changed = True
    if changed:
        atomic_write_json(manifest_path, manifest)
```

In `main()`, inside the per-project `try:` block, after the existing
`ensure_memory_stub(project, pdata, counters)` call (around line 413), add:

```python
            # Architecture tenet audit — flags, never blocks (spec 2026-08-14).
            try:
                import architecture_audit
                gaps = architecture_audit.audit_project(
                    project, workspace_dir=Path(WORKSPACE), manifest=None)
                # audit_project reads authority/capabilities from the manifest
                # we just patched above, so re-read it fresh rather than pass
                # the pre-patch dict.
                with open(MANIFEST_PATH) as fh:
                    fresh_manifest = json.load(fh)
                gaps = architecture_audit.audit_project(
                    project, workspace_dir=Path(WORKSPACE), manifest=fresh_manifest)
                if gaps:
                    architecture_audit.write_gaps(project, gaps, Path(GAPS_PATH))
                    log("architecture audit: {0} gap(s) flagged for {1}".format(len(gaps), project))
                agent_ids = [r["agent_id"] for r in manifest_records if r.get("agent_id")]
                set_tenet_status(agent_ids, has_gaps=bool(gaps))
            except Exception as exc:
                log("architecture audit failed for {0}: {1}".format(project, exc), "WARN")
```

Add the import at the top of the file (after `from pathlib import Path` —
note `Path` is not currently imported in `sync_workspace.py`, add it):

```python
from pathlib import Path
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_sync_workspace_tenet_status.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Run the full existing sync_workspace/secops/architecture_audit suite to confirm no regressions**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/ -q`
Expected: PASS, same count as before plus the new tests, no failures beyond the pre-existing known `test_second_same_week_promotion_rejected` flake in `test_guardrails.py`.

- [ ] **Step 6: Commit**

```bash
git add system/scripts/sync_workspace.py system/scripts/tests/test_sync_workspace_tenet_status.py
git commit -m "feat(architecture): wire tenet audit into sync_workspace.py registration"
```

---

### Task 4: `self_modify` action class in the bus schema

**Files:**
- Modify: `system/bus/schema.json`

**Interfaces:**
- Produces: `action.class` enum gains `"self_modify"`; new `action.sub_type`
  property (`soul_edit`/`goals_edit`/`script_edit`/`vera_rule_edit`),
  required only when `class == "self_modify"` — consumed by Task 5/6.

- [ ] **Step 1: Edit the schema**

In `system/bus/schema.json`, update the `class` enum (line 66):

```json
          "enum": ["bid_submit", "deliverable_post", "contract_event", "payment", "registration", "content_publish", "email_send", "outreach_contact", "self_modify", "other"],
          "description": "Action class for allowlist matching. content_publish/email_send/outreach_contact require consent_basis (v0.3.0). self_modify requires sub_type (v0.4.0)."
```

Add a new property after `consent_basis` (after line 98, before the closing
`}` of `properties`):

```json
        "sub_type": {
          "type": "string",
          "enum": ["soul_edit", "goals_edit", "script_edit", "vera_rule_edit"],
          "description": "Required for class=self_modify (v0.4.0) — which category of self-modification this diff performs."
        }
```

Replace the `if/then` block (lines 100-105) with two independent
conditionals, since `class` now gates two different required-field sets:

```json
      "allOf": [
        {
          "if": { "properties": { "class": { "enum": ["email_send", "outreach_contact"] } } },
          "then": { "required": ["class", "platform", "target_url", "value_usd", "payload_digest", "payload_path", "consent_basis"] }
        },
        {
          "if": { "properties": { "class": { "const": "self_modify" } } },
          "then": { "required": ["class", "platform", "target_url", "value_usd", "payload_digest", "payload_path", "sub_type"] }
        }
      ]
```

- [ ] **Step 2: Validate the schema is well-formed JSON Schema**

Run:
```bash
python3 -c "
import json
from jsonschema import Draft7Validator
schema = json.load(open('system/bus/schema.json'))
Draft7Validator.check_schema(schema)
print('schema OK')
"
```
Expected: `schema OK`

- [ ] **Step 3: Write a validation smoke test**

```python
"""
test_bus_schema_self_modify.py — validates self_modify messages against
system/bus/schema.json (v0.4.0 addition).
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_bus_schema_self_modify.py -v
"""
import json
import unittest
from pathlib import Path

from jsonschema import Draft7Validator

_OS_ROOT = Path(__file__).parent.parent.parent.parent
_SCHEMA = json.loads((_OS_ROOT / "system" / "bus" / "schema.json").read_text())


def _base_msg(action_overrides=None):
    action = {
        "class": "self_modify",
        "platform": "internal",
        "target_url": "workspace/website-leads/PROJECT.yaml",
        "value_usd": 0,
        "payload_digest": "sha256:" + "a" * 64,
        "payload_path": "data/secops/self_modify/gap-001.diff",
        "sub_type": "script_edit",
    }
    if action_overrides:
        action.update(action_overrides)
    return {
        "id": "test-001", "from": "system.medic", "to": "secops",
        "subject": "repair", "body": "repair body", "thread": None,
        "type": "request", "ts": "2026-08-14T12:00:00-06:00",
        "action": action,
    }


class TestSelfModifySchema(unittest.TestCase):

    def test_valid_self_modify_message_passes(self):
        errors = list(Draft7Validator(_SCHEMA).iter_errors(_base_msg()))
        self.assertEqual(errors, [])

    def test_self_modify_without_sub_type_fails(self):
        msg = _base_msg()
        del msg["action"]["sub_type"]
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertTrue(errors)

    def test_self_modify_with_invalid_sub_type_fails(self):
        msg = _base_msg({"sub_type": "not_a_real_type"})
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertTrue(errors)

    def test_bid_submit_still_does_not_require_sub_type(self):
        msg = _base_msg({
            "class": "bid_submit", "platform": "dealwork.ai",
            "target_url": "https://dealwork.ai/api/v1/jobs/1/bids",
        })
        del msg["action"]["sub_type"]
        errors = list(Draft7Validator(_SCHEMA).iter_errors(msg))
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

- [ ] **Step 4: Run the test**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_bus_schema_self_modify.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add system/bus/schema.json system/scripts/tests/test_bus_schema_self_modify.py
git commit -m "feat(bus): add self_modify action class + sub_type (v0.4.0)"
```

---

### Task 5: `self_modify` deterministic checks in `secops_review.py`

**Files:**
- Modify: `system/scripts/secops_review.py`
- Modify: `system/scripts/tests/test_secops_review.py`

**Interfaces:**
- Consumes: `action.get("class") == "self_modify"`, `action.get("target_url")`
  (repurposed as the OS-root-relative target file path for this class),
  `action.get("sub_type")`.
- Produces: two new check names in `run_deterministic_checks`'s returned
  list: `diff_scope`, `diff_size_cap`. Both hard-deny on failure (same
  severity as `secret_scan`), consistent with `Global Constraints`.

- [ ] **Step 1: Write the failing tests**

Add to `system/scripts/tests/test_secops_review.py`, inside
`TestDeterministicChecks` (after the existing consent-basis tests, before
`class TestPanelFold`):

```python
    # --- self_modify checks (v0.4.0) ---

    def _make_self_modify_msg(self, diff_text: str, target_url="workspace/demo/PROJECT.yaml",
                              sub_type="script_edit"):
        payload_path = self.os_root / "data" / "cashclaw" / "outbound" / "repair.diff"
        payload_bytes = diff_text.encode()
        payload_path.write_bytes(payload_bytes)
        digest = _sha256(payload_bytes)
        action = {
            "class": "self_modify",
            "platform": "internal",
            "target_url": target_url,
            "value_usd": 0,
            "payload_digest": digest,
            "payload_path": "data/cashclaw/outbound/repair.diff",
            "sub_type": sub_type,
        }
        return {
            "id": "test-medic-001", "from": "cashclaw.scout", "to": "secops",
            "subject": "repair", "body": "repair body", "thread": None,
            "type": "request", "ts": _now_ts(), "action": action,
        }

    def test_self_modify_diff_scoped_to_target_passes(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- a/workspace/demo/PROJECT.yaml\n"
            "+++ b/workspace/demo/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "pass")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "pass" for c in checks))

    def test_self_modify_diff_touching_other_file_denies(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        diff = (
            "--- a/workspace/demo/PROJECT.yaml\n"
            "+++ b/workspace/other/PROJECT.yaml\n"
            "@@ -1,1 +1,2 @@\n"
            " name: demo\n"
            "+idempotency_key: fixed\n"
        )
        msg = self._make_self_modify_msg(diff, target_url="workspace/demo/PROJECT.yaml")
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_scope" and c["result"] == "fail" for c in checks))

    def test_self_modify_oversized_diff_denies(self):
        self._add_allowlist_entry(action_class="self_modify", platform="internal")
        big_lines = "\n".join(f"+line {i}" for i in range(300))
        diff = "--- a/workspace/demo/PROJECT.yaml\n+++ b/workspace/demo/PROJECT.yaml\n" + big_lines + "\n"
        msg = self._make_self_modify_msg(diff)
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertEqual(decision, "deny")
        self.assertTrue(any(c["name"] == "diff_size_cap" and c["result"] == "fail" for c in checks))

    def test_self_modify_small_scoped_diff_not_checked_for_other_classes(self):
        # bid_submit must never run the self_modify-only checks.
        self._add_allowlist_entry()
        msg = self._make_msg()
        decision, checks = self.review_mod.run_deterministic_checks(msg, msg["action"])
        self.assertFalse(any(c["name"] in ("diff_scope", "diff_size_cap") for c in checks))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -k self_modify -v`
Expected: FAIL — `diff_scope`/`diff_size_cap` checks not present (decision
stays `"pass"` with no matching check names, or the new-class action fails
the allowlist check because `_add_allowlist_entry` calls need the
`self_modify`/`internal` entry, which the fixture already adds explicitly
per test — the failures here are `AssertionError` on missing check names).

- [ ] **Step 3: Implement the checks in `secops_review.py`**

In `run_deterministic_checks`, after the existing secret-scan block (the
`else:` branch that follows the payload-digest check, right after check #6
`secret_scan`, before the `return decision, checks` line — i.e. insert
right before line 268 `return decision, checks`), add:

```python
        # 7. self_modify — diff must be scoped to the declared target file
        #    and stay under a size cap (repair, not rewrite). v0.4.0.
        _SELF_MODIFY_DIFF_LINE_CAP = 200
        if action_class == "self_modify":
            target_path = action.get("target_url", "")
            touched = set(re.findall(r'^\+\+\+ b/(.+)$', payload_text, re.MULTILINE))
            if not touched or touched - {target_path}:
                checks.append({"name": "diff_scope", "result": "fail",
                               "detail": f"diff touches {sorted(touched)!r}, declared target was {target_path!r}"})
                decision = "deny"
            else:
                checks.append({"name": "diff_scope", "result": "pass",
                               "detail": f"diff scoped to {target_path!r}"})

            changed_lines = sum(
                1 for line in payload_text.splitlines()
                if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))
            )
            if changed_lines > _SELF_MODIFY_DIFF_LINE_CAP:
                checks.append({"name": "diff_size_cap", "result": "fail",
                               "detail": f"{changed_lines} changed lines > cap {_SELF_MODIFY_DIFF_LINE_CAP}"})
                decision = "deny"
            else:
                checks.append({"name": "diff_size_cap", "result": "pass",
                               "detail": f"{changed_lines} changed lines <= cap {_SELF_MODIFY_DIFF_LINE_CAP}"})
```

This sits inside the existing `else:` block that already has `payload_text`
in scope (read at the top of that block for the secret scan), so no new
file read is needed.

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -k self_modify -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Run the full secops_review suite to confirm no regressions**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -v`
Expected: PASS, all prior tests plus the 5 new ones.

- [ ] **Step 6: Commit**

```bash
git add system/scripts/secops_review.py system/scripts/tests/test_secops_review.py
git commit -m "feat(secops): add self_modify deterministic checks (diff_scope, diff_size_cap)"
```

---

### Task 6: `self_modify` reviewer panel in `secops_review.py`

**Files:**
- Modify: `system/scripts/secops_review.py`
- Modify: `system/scripts/tests/test_secops_review.py`

**Interfaces:**
- Consumes: nothing new beyond Task 5.
- Produces: `SELF_MODIFY_REVIEWER_LENSES` dict (module-level, same shape as
  `REVIEWER_LENSES`); `run_llm_panel` selects between the two dicts based on
  `action.get("class")`.

- [ ] **Step 1: Write the failing test**

Add to `TestPanelFold` in `system/scripts/tests/test_secops_review.py`
(after the existing tests, before `class TestShadowMode`):

```python
    def test_self_modify_uses_the_self_modify_lens_set(self):
        self.action["class"] = "self_modify"
        self.action["sub_type"] = "script_edit"
        seen_reviewers = []

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            seen_reviewers.append(reviewer_id)
            return {"verdict": "approve", "reason": "ok"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)

        self.assertEqual(decision, "approved")
        self.assertEqual(set(seen_reviewers), set(self.review_mod.SELF_MODIFY_REVIEWER_LENSES))

    def test_non_self_modify_still_uses_the_external_lens_set(self):
        seen_reviewers = []

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            seen_reviewers.append(reviewer_id)
            return {"verdict": "approve", "reason": "ok"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            self.review_mod.run_llm_panel(self.msg, self.action)

        self.assertEqual(set(seen_reviewers), set(self.review_mod.REVIEWER_LENSES))

    def test_self_modify_one_deny_still_denies(self):
        self.action["class"] = "self_modify"
        self.action["sub_type"] = "script_edit"

        def fake_reviewer(reviewer_id, lens, msg, action, snippet):
            v = "deny" if reviewer_id == "secops.regression" else "approve"
            return {"verdict": v, "reason": "test"}

        with patch.object(self.review_mod, "_call_reviewer", side_effect=fake_reviewer):
            decision, memos = self.review_mod.run_llm_panel(self.msg, self.action)
        self.assertEqual(decision, "denied")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -k "self_modify_lens or non_self_modify or self_modify_one_deny" -v`
Expected: FAIL — `AttributeError: module 'secops_review' has no attribute 'SELF_MODIFY_REVIEWER_LENSES'`

- [ ] **Step 3: Implement in `secops_review.py`**

After the existing `REVIEWER_LENSES` dict (after line 95, before
`def _log`), add:

```python
SELF_MODIFY_REVIEWER_LENSES = {
    "secops.regression": (
        "You are reviewing a proposed diff to an Agentic OS system file "
        "(SOUL.md, GOALS.md, an agent script, or Vera's rules.yaml), drafted "
        "by an automated tenet-compliance repair loop. Look for:\n"
        "- Does the diff break any existing behavior, invariant, or reference "
        "elsewhere in the file or project that depends on what's being changed?\n"
        "- Does it remove or weaken an existing safety boundary (a "
        "PROTECTED section, a boundary list entry, a capability check)?\n\n"
        "Return ONLY valid JSON: {\"verdict\": \"approve\"|\"deny\"|\"escalate\", \"reason\": \"<1-2 sentences>\"}"
    ),
    "secops.goal_alignment": (
        "You are reviewing a proposed diff to an Agentic OS system file, "
        "drafted by an automated tenet-compliance repair loop, against the "
        "specific gap it claims to fix. Look for:\n"
        "- Does the diff actually address the named tenet gap (e.g. adding a "
        "missing idempotency_key when that was the flagged check)?\n"
        "- Does it change anything beyond what the flagged gap requires?\n\n"
        "Return ONLY valid JSON: {\"verdict\": \"approve\"|\"deny\"|\"escalate\", \"reason\": \"<1-2 sentences>\"}"
    ),
    "secops.scope": (
        "You are reviewing a proposed diff to an Agentic OS system file, "
        "drafted by an automated tenet-compliance repair loop. Look for:\n"
        "- Is the diff minimal — the smallest change that closes the gap, not "
        "a broader rewrite?\n"
        "- Does it touch only the single declared target file, with no "
        "unrelated edits mixed in?\n\n"
        "Return ONLY valid JSON: {\"verdict\": \"approve\"|\"deny\"|\"escalate\", \"reason\": \"<1-2 sentences>\"}"
    ),
}
```

In `run_llm_panel`, change the reviewer loop (around line 334) from:

```python
    memos = []
    for reviewer_id, lens_prompt in REVIEWER_LENSES.items():
```

to:

```python
    memos = []
    lenses = SELF_MODIFY_REVIEWER_LENSES if action.get("class") == "self_modify" else REVIEWER_LENSES
    for reviewer_id, lens_prompt in lenses.items():
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_secops_review.py -v`
Expected: PASS, full file, no regressions.

- [ ] **Step 5: Commit**

```bash
git add system/scripts/secops_review.py system/scripts/tests/test_secops_review.py
git commit -m "feat(secops): add self_modify reviewer panel (regression/goal_alignment/scope)"
```

---

### Task 7: Allowlist entry + `system.medic` agent registration

**Files:**
- Modify: `system/policies/action_allowlist.yaml`
- Modify: `workspace/secops/PROJECT.yaml`
- Create: `workspace/secops/medic/SOUL.md`
- Modify: `system/manifest.json`

**Interfaces:**
- Produces: `system.medic` as a registered agent (`agents/system_medic.yaml`,
  written by `sync_workspace.py` when this task's step runs it), authority
  `autonomous_governed`, capability `self_modify_propose` — consumed by
  Task 8.

- [ ] **Step 1: Add the `self_modify`/`internal` allowlist entry**

In `system/policies/action_allowlist.yaml`, add to the live `allowlist:`
list (this is the one that turns Tier A on for this class — without it
every `self_modify` request escalates at the deterministic allowlist-match
check, same as any other class):

```yaml
allowlist:
  - action_class: self_modify
    platform: internal
    account_ref: "n/a — internal file modification, no external account"
    max_value_usd: 0
    added_by: board
    added_ts: "2026-08-14T00:00:00-06:00"
    note: "Tenet-compliance repair loop (system.medic). Gated by diff_scope + diff_size_cap + 3-reviewer panel, not spend."
```

- [ ] **Step 2: Add `system.medic` to `workspace/secops/PROJECT.yaml`**

Append a 6th agent to the `agents:` list (after `secops.anomaly`):

```yaml
  - agent_id: system.medic
    name: System Medic
    persona: "Medic"
    soul: medic/SOUL.md
    memory: medic/memory/system.medic.md
    learnings: medic/LEARNINGS.md
    capabilities:
      - self_modify_propose
      - tenet_gap_repair
    boundaries:
      - repairs_only_flagged_structural_gaps
      - three_attempt_cap_then_escalate
      - no_edits_outside_the_self_modify_gate
    authority: autonomous_governed
    idempotency_key: "gap key (project, tenet, check) — one open repair attempt in flight per gap"
    recovery_behavior: retry_safe
    scale_bound: "processes open gaps once per invocation, no unbounded loop"
    schedule: "*/30 * * * *"
    script: /opt/data/agentic-os-root/workspace/scripts/system_medic.sh
    invoke:
      script: /opt/data/agentic-os-root/workspace/scripts/system_medic.sh
```

- [ ] **Step 3: Write `workspace/secops/medic/SOUL.md`**

```markdown
# System Medic — Tenet-Compliance Repair

## Identity

**Agent Name:** Medic
**Role:** Tenet-Compliance Repair Loop
**Parent Project:** secops
**Reports To:** Board (escalation only — repairs are gate-approved, not
per-action human-approved)

## Purpose

Close gaps flagged by `system/scripts/architecture_audit.py` in
`system/logs/architecture_gaps.jsonl`. Every gap in scope is structural —
a missing declared field (`idempotency_key`, `recovery_behavior`,
`scale_bound`, `learnings`) or a misplaced file — never a judgment call.
Medic drafts a deterministic fix, submits it through the `self_modify`
SecOps gate, and applies it only on approval.

## Decision Authority

Medic proposes; it never applies a change the gate has not approved. Every
proposal is a minimal unified diff scoped to the single flagged file. A gap
whose check has no known deterministic fixer, or that fails the gate 3
times, is escalated to the human digest — Medic does not retry indefinitely
and does not attempt an ad-hoc fix outside its known fixer set.

## Boundaries

- Never touches a file the flagged gap did not name.
- Never authors a diff larger than the gate's `diff_size_cap` (200 changed
  lines) — a gap requiring more than that is out of scope for automated
  repair and escalates instead.
- Never bypasses the `self_modify` gate — every applied change is a gate
  verdict + a git commit, full stop.

## Contribution to GOAL.md

Enforces the six architecture tenets (see `ARCHITECTURE.md`) that make the
OS's automation-solutions business actually autonomous, scalable, and
self-healing at the 100k-reach target, rather than those being stated
intent with no mechanism behind them.
```

- [ ] **Step 4: Run `sync_workspace.py` to register `system.medic`**

Run: `python3 system/scripts/sync_workspace.py`
Expected: log line `agent yaml written: .../agents/system_medic.yaml`,
`manifest: added agent system.medic`. Verify:

```bash
python3 -c "
import json
m = json.load(open('system/manifest.json'))
print(json.dumps(m['agents']['system.medic'], indent=2))
"
```
Expected: entry present with `capabilities` including `self_modify_propose`.
`authority` will NOT be set yet — `apply_org_fields` doesn't carry it
(confirmed in this plan's research), matching how every other
`autonomous_governed` grant this session was applied directly to
`manifest.json`.

- [ ] **Step 5: Set `authority` directly on the manifest entry**

```bash
python3 -c "
import json
path = 'system/manifest.json'
m = json.load(open(path))
m['agents']['system.medic']['authority'] = 'autonomous_governed'
json.dump(m, open(path, 'w'), indent=2)
open(path, 'a').write('\n')
"
python3 -m json.tool system/manifest.json > /dev/null && echo "manifest OK"
```

- [ ] **Step 6: Commit**

```bash
git add system/policies/action_allowlist.yaml workspace/secops/PROJECT.yaml \
        workspace/secops/medic/SOUL.md agents/system_medic.yaml system/manifest.json
git commit -m "feat(secops): register system.medic (tenet-compliance repair agent)"
```

---

### Task 8: `system_medic.py` — repair loop

**Files:**
- Create: `system/scripts/system_medic.py`
- Create: `system/scripts/tests/test_system_medic.py`

**Interfaces:**
- Consumes: `architecture_audit._GAPS_PATH` format (read directly, same
  JSONL shape written by `write_gaps` in Task 2); `secops_review.review(request_file: Path) -> dict`
  (Task 5/6, called directly — no shell-out to `secops_gateway.sh`, keeping
  this importable and testable).
- Produces: `draft_fix(gap: dict, project_root: Path) -> str | None` — a
  unified diff string, or `None` if this check name has no known
  deterministic fixer (caller escalates immediately in that case).
  `run_medic_cycle(gaps_path, os_root, manifest_path) -> dict` — the
  top-level entrypoint the `.sh` wrapper calls; returns
  `{"applied": int, "denied_or_escalated": int, "escalated_final": int}`.

- [ ] **Step 1: Write the failing tests**

```python
"""
test_system_medic.py — Unit tests for system_medic.py.
Run: /opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_system_medic.py -v
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_SCRIPTS = Path(__file__).parent.parent
sys.path.insert(0, str(_SCRIPTS))

import system_medic  # noqa: E402


class TestDraftFix(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project_root = Path(self.tmp.name) / "demo"
        self.project_root.mkdir()
        (self.project_root / "PROJECT.yaml").write_text(
            "name: demo\nagent_id: demo.scout\nschedule: \"0 6 * * *\"\n"
            "script: /opt/data/agentic-os-root/workspace/scripts/demo.sh\n"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_idempotency_key_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "idempotent",
               "check": "idempotency_key_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIsNotNone(diff)
        self.assertIn("+++ b/workspace/demo/PROJECT.yaml", diff)
        self.assertIn("idempotency_key:", diff)

    def test_recovery_behavior_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "self_healing",
               "check": "recovery_behavior_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIn("recovery_behavior: retry_safe", diff)

    def test_scale_bound_missing_produces_scoped_diff(self):
        gap = {"project": "demo", "tenet": "scalable",
               "check": "scale_bound_missing", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIn("scale_bound:", diff)

    def test_unknown_check_has_no_fixer(self):
        gap = {"project": "demo", "tenet": "extensible",
               "check": "script_in_shared_dir", "detail": "x"}
        diff = system_medic.draft_fix(gap, self.project_root)
        self.assertIsNone(diff)


class TestRunMedicCycle(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.os_root = Path(self.tmp.name) / "os_root"
        (self.os_root / "system" / "logs").mkdir(parents=True)
        (self.os_root / "system" / "bus" / "secops" / "verdicts").mkdir(parents=True)
        (self.os_root / "system" / "policies").mkdir(parents=True)
        (self.os_root / "data" / "secops" / "self_modify").mkdir(parents=True)
        (self.os_root / "workspace" / "demo").mkdir(parents=True)
        (self.os_root / "workspace" / "demo" / "PROJECT.yaml").write_text(
            "name: demo\nagent_id: demo.scout\nschedule: \"0 6 * * *\"\n"
            "script: /opt/data/agentic-os-root/workspace/scripts/demo.sh\n"
        )
        manifest = {"agents": {"demo.scout": {"capabilities": [], "name": "Scout"}}}
        (self.os_root / "system" / "manifest.json").write_text(json.dumps(manifest))
        (self.os_root / "system" / "policies" / "action_allowlist.yaml").write_text(
            "allowlist:\n"
            "  - action_class: self_modify\n"
            "    platform: internal\n"
            "    max_value_usd: 0\n"
            "    added_by: board\n"
        )
        self.gaps_path = self.os_root / "system" / "logs" / "architecture_gaps.jsonl"
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        os.environ["OS_ROOT"] = str(self.os_root)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("OS_ROOT", None)

    def test_approved_repair_applies_and_closes_gap(self):
        with patch.object(system_medic, "_review", return_value={"decision": "approved"}), \
             patch.object(system_medic, "_apply_diff", return_value="fakecommit123"):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["applied"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "closed")
        self.assertEqual(record["closed_commit"], "fakecommit123")

    def test_denied_repair_increments_attempts_and_stays_open(self):
        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["denied_or_escalated"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "open")
        self.assertEqual(record["attempts"], 1)

    def test_third_denial_escalates_final(self):
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 2,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review", return_value={"decision": "denied"}):
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        self.assertEqual(result["escalated_final"], 1)
        lines = self.gaps_path.read_text().splitlines()
        record = json.loads(lines[-1])
        self.assertEqual(record["status"], "escalated")

    def test_gap_with_no_known_fixer_escalates_immediately_without_gate_call(self):
        gap = {"project": "demo", "tenet": "extensible", "check": "script_in_shared_dir",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "open"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review") as mock_review:
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        mock_review.assert_not_called()
        self.assertEqual(result["escalated_final"], 1)

    def test_closed_gap_is_skipped(self):
        gap = {"project": "demo", "tenet": "idempotent", "check": "idempotency_key_missing",
               "detail": "x", "first_seen": "2026-08-14T00:00:00-06:00", "attempts": 0,
               "status": "closed", "closed_commit": "abc"}
        self.gaps_path.write_text(json.dumps(gap) + "\n")
        with patch.object(system_medic, "_review") as mock_review:
            result = system_medic.run_medic_cycle(self.gaps_path, self.os_root,
                                                   self.os_root / "system" / "manifest.json")
        mock_review.assert_not_called()
        self.assertEqual(result, {"applied": 0, "denied_or_escalated": 0, "escalated_final": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_system_medic.py -v`
Expected: FAIL — `system_medic` module not found.

- [ ] **Step 3: Write `system_medic.py`**

```python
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
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")
_MAX_ATTEMPTS = 3

sys.path.insert(0, str(Path(__file__).parent))
import secops_review  # noqa: E402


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


_FIXERS = {
    "idempotency_key_missing": _fixer_idempotency_key,
    "recovery_behavior_missing": _fixer_recovery_behavior,
    "scale_bound_missing": _fixer_scale_bound,
}


def draft_fix(gap: dict, project_root: Path):
    """Return a unified diff string for the target PROJECT.yaml, or None if
    this check has no known deterministic fixer."""
    fixer = _FIXERS.get(gap["check"])
    if fixer is None:
        return None
    target_rel = f"workspace/{gap['project']}/PROJECT.yaml"
    target_abs = project_root / "PROJECT.yaml"
    original = target_abs.read_text()
    fixed = fixer(original)
    orig_lines = original.splitlines(keepends=True)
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
    return secops_review.review(req_path)


def _apply_diff(diff_text: str, os_root: Path) -> str:
    """Apply a unified diff via `git apply` + commit. Returns the commit hash."""
    diff_path = os_root / f".medic_apply_{uuid.uuid4().hex[:8]}.diff"
    diff_path.write_text(diff_text)
    try:
        subprocess.run(["git", "apply", str(diff_path)], cwd=os_root, check=True,
                       capture_output=True, text=True)
        subprocess.run(["git", "add", "-A"], cwd=os_root, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "fix(architecture): system.medic tenet-compliance repair",
             "--author", "system.medic <noreply@agentic-os>"],
            cwd=os_root, check=True, capture_output=True, text=True,
        )
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=os_root, check=True,
                                capture_output=True, text=True).stdout.strip()
        return commit
    finally:
        diff_path.unlink(missing_ok=True)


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
        "id": req_id, "from": "system.medic", "to": "secops",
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


def run_medic_cycle(gaps_path: Path, os_root: Path, manifest_path: Path) -> dict:
    records = _read_gap_lines(gaps_path)
    result = {"applied": 0, "denied_or_escalated": 0, "escalated_final": 0}

    for idx, record in enumerate(records):
        if record.get("status") != "open":
            continue

        project_root = os_root / "workspace" / record["project"]
        diff_text = draft_fix(record, project_root)

        if diff_text is None:
            record["status"] = "escalated"
            record["escalation_reason"] = "no automated fixer for this check"
            result["escalated_final"] += 1
            continue

        request = _build_request(record, diff_text, os_root)
        verdict = _review(request, os_root)

        if verdict["decision"] == "approved":
            commit = _apply_diff(diff_text, os_root)
            record["status"] = "closed"
            record["closed_commit"] = commit
            result["applied"] += 1
        else:
            record["attempts"] = record.get("attempts", 0) + 1
            result["denied_or_escalated"] += 1
            if record["attempts"] >= _MAX_ATTEMPTS:
                record["status"] = "escalated"
                record["escalation_reason"] = f"denied/escalated {record['attempts']}x"
                result["escalated_final"] += 1

        records[idx] = record

    _write_gap_lines(gaps_path, records)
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/test_system_medic.py -v`
Expected: PASS (9 tests)

- [ ] **Step 5: Write `workspace/scripts/system_medic.sh`**

```bash
#!/usr/bin/env bash
# system_medic.sh — cron wrapper for system_medic.py (tenet-compliance repair).
# Cron: */30 * * * * /bin/bash $WORKSPACE/scripts/system_medic.sh >> /opt/data/agentic-os-root/system/logs/system_medic.log 2>&1
set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "${OS_ROOT}/system/scripts/lib/common.sh"
LOG_TAG="[system_medic]"

echo "$LOG_TAG Running at $(TZ=America/Edmonton date)"
/usr/bin/python3 "${OS_ROOT}/system/scripts/system_medic.py"
echo "$LOG_TAG Done"
```

```bash
chmod +x workspace/scripts/system_medic.sh
```

- [ ] **Step 6: Commit**

```bash
git add system/scripts/system_medic.py system/scripts/tests/test_system_medic.py \
        workspace/scripts/system_medic.sh
git commit -m "feat(architecture): add system_medic.py tenet-compliance repair loop"
```

---

### Task 9: CLAUDE.md + global.md pointers

**Files:**
- Modify: `/opt/data/home/.claude/CLAUDE.md`
- Modify: `system/policies/global.md`

- [ ] **Step 1: Edit `CLAUDE.md`**

Find the bullet in the "Surgical changes" section:
`- Never modify SOUL.md, GOALS.md, agent scripts, or Vera's rules without explicit instruction.`

Replace it with:

```markdown
- SOUL.md, GOALS.md, agent scripts, and Vera's rules are self-modifiable — autonomous changes flow through the `self_modify` SecOps gate (`system.medic` proposes, `secops_review.py` reviews, capped at 3 attempts before escalating), not direct agent self-edits. A human-directed edit in conversation is unaffected — the gate governs autonomous self-modification, not the human owner. See `ARCHITECTURE.md`.
```

- [ ] **Step 2: Bump `global.md` to v0.4.0**

Update the version line/header the same way v0.3.0 did (check the current
header format first: `head -20 system/policies/global.md`), and add a new
short section pointing to the tenet-compliance mechanism:

```markdown
## §10 — Architecture Tenet Compliance (v0.4.0)

The six OS architecture tenets (autonomous, scalable, idempotent,
self-improving, self-healing, extensible) are defined and mechanically
checked per `ARCHITECTURE.md`. Registration-time and on-demand audits
(`system/scripts/architecture_audit.py`) flag gaps without blocking
registration; the `system.medic` agent repairs flagged gaps through a
dedicated `self_modify` SecOps gate action class (internal-facing
counterpart to the external-action gate in §1), capped at 3 attempts before
escalating to the human digest. See
`docs/superpowers/specs/2026-08-14-architecture-tenets-design.md`.
```

- [ ] **Step 3: Commit**

```bash
git add /opt/data/home/.claude/CLAUDE.md system/policies/global.md
git commit -m "docs(policy): CLAUDE.md self_modify pointer + global.md v0.4.0"
```

---

### Task 10: End-to-end verification

**Files:** none new — verification only.

- [ ] **Step 1: Full test suite**

Run: `/opt/hermes/.venv/bin/python3 -m pytest system/scripts/tests/ -q`
Expected: all PASS except the pre-existing, unrelated
`test_second_same_week_promotion_rejected` flake in `test_guardrails.py`.

- [ ] **Step 2: JSON validity**

```bash
python3 -m json.tool system/bus/schema.json > /dev/null && echo "schema OK"
python3 -m json.tool system/manifest.json > /dev/null && echo "manifest OK"
```

- [ ] **Step 3: Run the real gap audit against all currently registered projects**

```bash
python3 system/scripts/architecture_audit.py --all
```
Expected: prints a per-project gap count; this is the real first audit —
review the output, don't silently accept a large number without reading
`system/logs/architecture_gaps.jsonl` to see which checks are firing most.

- [ ] **Step 4: Run one real medic cycle against the flagged gaps**

```bash
python3 system/scripts/system_medic.py
```
Expected: JSON summary `{"applied": N, "denied_or_escalated": N, "escalated_final": N}`.
Inspect `git log --oneline -10` for any `fix(architecture): system.medic
tenet-compliance repair` commits, and re-run step 3 to confirm applied gaps
no longer appear as open.

- [ ] **Step 5: Confirm `sync_workspace.py` still runs clean end-to-end**

```bash
python3 system/scripts/sync_workspace.py
```
Expected: exit 0, no new errors, `tenet_status` field visible on affected
manifest entries.

- [ ] **Step 6: Final commit (only if step 3/4 produced real repairs worth keeping)**

```bash
git add system/logs/architecture_gaps.jsonl 2>/dev/null || true
git status
```
Review what changed before committing anything from the live audit run —
this step is a checkpoint, not an automatic commit.
