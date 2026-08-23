# Hermes Capability Rollout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Register `/opt/hermes` as OS infrastructure and give it access to the OS-authored Claude Code skills (currently zero overlap), so Hermes-driven automation reasons with the same operating knowledge Claude Code already has — without touching the network-gating, paid-model, or approval invariants.

**Architecture:** One new one-way sync script (`system/scripts/hermes_skills_sync.py`) mirrors a fixed allowlist of OS-authored skill directories into a dedicated `agentic-os/` namespace under each Hermes home, wiping and recopying that namespace each run (no incremental/hash tracking — the skill set is small and the operation is cheap, so YAGNI on manifest machinery). A cron entry keeps it current. `system/manifest.json` gets a real entry for Hermes so `architecture_audit.py` and the two agents that already reference it (`network_coordinator`, `engineering.lead`) point at something concrete.

**Tech Stack:** Python 3 (stdlib only: `shutil`, `pathlib`, `hashlib` not needed — see YAGNI note above), pytest, existing `system/crontab.active` cron format.

**Spec:** This plan *is* the spec — it was scoped directly in conversation (see task rationale inline; no separate spec doc). Phases 2–4 of the broader "fulfill Hermes' potential" roadmap (enabling browser/web/social toolsets, gating autonomous skill-creation under `self_modify`) are **not** planned here — they need explicit per-toolset sign-off from Elias (`engineering.lead`, who holds the `hermes_and_ren_oversight` capability) before they can be scoped. See "Deferred phases" at the bottom.

## Global Constraints

- Never let a Hermes-facing change call a model provider directly or bypass the loopback OmniRoute proxy (`system/policies/global.md:145`).
- Free-tier models only; no new paid API dependency without explicit human approval.
- No agent output reaches an external platform without human approval (sole exception: `system.daily_brief` → Telegram) — not implicated by this plan (skill sync is filesystem-only, no external send).
- `system/hermes_lite_home/*` is gitignored except `config.yaml` (`.gitignore:19-20`) — anything this plan writes under `system/hermes_lite_home/skills/` is runtime state, not committed.
- Sync direction is one-way: Claude Code skills → Hermes. Never write back from a Hermes skill directory into `.claude/skills/` — Hermes must not silently mutate OS-authored source.
- System timezone is America/Edmonton.

---

## File Structure

- `system/scripts/hermes_skills_sync.py` — new. Defines the source allowlist, syncs into both known Hermes homes, logs one line per run to `system/logs/hermes_skills_sync.log`.
- `system/scripts/tests/test_hermes_skills_sync.py` — new. Exercises sync/re-sync/removal against temp directories (no real Hermes homes touched).
- `system/crontab.active` — modified. One new nightly line.
- `system/manifest.json` — modified. New `infrastructure` entry for Hermes (not an `agents` entry — it has no SOUL.md/persona; it's a shared inference/tooling layer two agents already declare dependencies on).

---

### Task 1: `hermes_skills_sync.py` — sync script + test

**Files:**
- Create: `system/scripts/hermes_skills_sync.py`
- Create: `system/scripts/tests/test_hermes_skills_sync.py`

**Interfaces:**
- Produces: `sync_all(sources: list[pathlib.Path], dest_roots: list[pathlib.Path]) -> dict[str, list[str]]` — returns `{dest_root_str: [synced_skill_names]}`. This is what the test calls directly; `main()` wraps it with the real allowlist/homes and file logging.
- Produces: `collect_sources(repo_skills_dir: pathlib.Path, user_skills_dir: pathlib.Path, user_allowlist: list[str]) -> list[pathlib.Path]` — resolves the two source locations into a flat list of skill directories that exist.

**Source allowlist rationale (why these and not the other 34 in `~/.claude/skills/`):**
- All 8 directories under `.claude/skills/` (repo-tracked, OS-authored): `agent-roster-changes`, `cross-module-contract-check`, `legal-compliance-review`, `merging-into-live-agentic-os`, `rebootable-daemon`, `soul-alignment-audit`, `tenet-loop-ops`, `tool-provisioning`.
- 4 directories under `~/.claude/skills/` that are OS operations tooling the user built for this project specifically: `calendar-sync-ops`, `career-market-intel`, `internal-service-integration`, `telegram-daemon-ops`.
- Excluded: the other 30 dirs under `~/.claude/skills/` (`copywriting`, `cro`, `gsap-*`, `offers`, `pricing`, `stop-slop`, etc.) — these are generic marketplace-installed skills, not OS-authored, and don't belong in a namespace meant to carry the OS's own operating knowledge into Hermes.

**Format note (checked, no conversion needed):** both `.claude/skills/*/SKILL.md` and Hermes' `SKILL.md` format use the same required YAML frontmatter fields (`name`, `description`) — confirmed by reading `tenet-loop-ops/SKILL.md` and `calendar-sync-ops/SKILL.md` against `/opt/hermes/tools/skills_tool.py`'s documented format. Directories copy as-is; no frontmatter rewriting step.

- [ ] **Step 1: Write the failing test**

```python
# system/scripts/tests/test_hermes_skills_sync.py
"""test_hermes_skills_sync.py — verifies the one-way OS-skills -> Hermes sync.

Covers: initial sync creates the agentic-os/ namespace with the right skill
dirs; re-sync after editing a source file updates the copy; re-sync after
removing a source skill removes the stale copy (this is the main risk of
the wipe-and-recopy design — prove it actually wipes).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hermes_skills_sync import collect_sources, sync_all  # noqa: E402


def _make_skill(root: Path, name: str, description: str = "desc") -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n"
    )
    return d


def test_collect_sources_reads_repo_and_user_dirs(tmp_path):
    repo_skills = tmp_path / "repo" / ".claude" / "skills"
    user_skills = tmp_path / "home" / ".claude" / "skills"
    _make_skill(repo_skills, "tenet-loop-ops")
    _make_skill(repo_skills, "tool-provisioning")
    _make_skill(user_skills, "calendar-sync-ops")
    _make_skill(user_skills, "copywriting")  # not in allowlist

    sources = collect_sources(
        repo_skills, user_skills, user_allowlist=["calendar-sync-ops"]
    )

    names = sorted(p.name for p in sources)
    assert names == ["calendar-sync-ops", "tenet-loop-ops", "tool-provisioning"]


def test_sync_all_creates_updates_and_removes(tmp_path):
    src_a = _make_skill(tmp_path / "src", "skill-a", "v1")
    src_b = _make_skill(tmp_path / "src", "skill-b", "v1")
    dest_root = tmp_path / "hermes_home" / "skills"

    result = sync_all([src_a, src_b], [dest_root])

    dest_ns = dest_root / "agentic-os"
    assert sorted(result[str(dest_root)]) == ["skill-a", "skill-b"]
    assert (dest_ns / "skill-a" / "SKILL.md").read_text().count("v1") == 1
    assert (dest_ns / "skill-b" / "SKILL.md").exists()

    # Edit skill-a, drop skill-b, re-sync
    (src_a / "SKILL.md").write_text(
        "---\nname: skill-a\ndescription: v2\n---\n\n# skill-a\n"
    )
    result2 = sync_all([src_a], [dest_root])

    assert result2[str(dest_root)] == ["skill-a"]
    assert "v2" in (dest_ns / "skill-a" / "SKILL.md").read_text()
    assert not (dest_ns / "skill-b").exists()  # stale copy removed


def test_sync_all_writes_to_multiple_dest_roots(tmp_path):
    src_a = _make_skill(tmp_path / "src", "skill-a")
    dest1 = tmp_path / "home1" / "skills"
    dest2 = tmp_path / "home2" / "skills"

    result = sync_all([src_a], [dest1, dest2])

    assert (dest1 / "agentic-os" / "skill-a" / "SKILL.md").exists()
    assert (dest2 / "agentic-os" / "skill-a" / "SKILL.md").exists()
    assert result[str(dest1)] == ["skill-a"]
    assert result[str(dest2)] == ["skill-a"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /opt/data/agentic-os-root && python3 -m pytest system/scripts/tests/test_hermes_skills_sync.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'hermes_skills_sync'`

- [ ] **Step 3: Write the implementation**

```python
#!/usr/bin/env python3
"""hermes_skills_sync.py — one-way mirror of OS-authored Claude Code skills
into Hermes' skills/agentic-os/ namespace, in every known Hermes home.

Why wipe-and-recopy instead of a hash manifest: the source set is ~12 small
skill directories and this runs at most nightly, so incremental sync tracking
(à la /opt/hermes/tools/skills_sync.py's origin-hash manifest, built for
hundreds of bundled skills with user-customization detection) is unneeded
complexity here. The agentic-os/ namespace is exclusively owned by this
script, so a full rmtree+copytree each run is safe and simplest.

Usage: python3 hermes_skills_sync.py
"""
import logging
import shutil
import sys
from pathlib import Path

OS_ROOT = Path(__file__).resolve().parents[2]
REPO_SKILLS_DIR = OS_ROOT / ".claude" / "skills"
USER_SKILLS_DIR = Path.home() / ".claude" / "skills"
USER_ALLOWLIST = [
    "calendar-sync-ops",
    "career-market-intel",
    "internal-service-integration",
    "telegram-daemon-ops",
]
DEST_ROOTS = [
    Path.home() / ".hermes" / "skills",
    OS_ROOT / "system" / "hermes_lite_home" / "skills",
]
LOG_FILE = OS_ROOT / "system" / "logs" / "hermes_skills_sync.log"


def collect_sources(
    repo_skills_dir: Path, user_skills_dir: Path, user_allowlist: list
) -> list:
    """Resolve the repo + allowlisted user skill dirs into existing paths."""
    sources = []
    if repo_skills_dir.is_dir():
        sources.extend(sorted(p for p in repo_skills_dir.iterdir() if p.is_dir()))
    for name in user_allowlist:
        candidate = user_skills_dir / name
        if candidate.is_dir():
            sources.append(candidate)
    return sources


def sync_all(sources: list, dest_roots: list) -> dict:
    """Mirror `sources` into `<dest_root>/agentic-os/` for each dest_root.

    Returns {str(dest_root): [synced skill names]}.
    """
    results = {}
    for dest_root in dest_roots:
        namespace = dest_root / "agentic-os"
        if namespace.exists():
            shutil.rmtree(namespace)
        namespace.mkdir(parents=True, exist_ok=True)
        synced = []
        for src in sources:
            shutil.copytree(src, namespace / src.name)
            synced.append(src.name)
        results[str(dest_root)] = sorted(synced)
    return results


def main() -> int:
    logging.basicConfig(
        filename=str(LOG_FILE),
        level=logging.INFO,
        format="%(asctime)s hermes_skills_sync %(levelname)s %(message)s",
    )
    sources = collect_sources(REPO_SKILLS_DIR, USER_SKILLS_DIR, USER_ALLOWLIST)
    if not sources:
        logging.error("no source skills found, aborting sync")
        return 1
    results = sync_all(sources, DEST_ROOTS)
    for dest_root, names in results.items():
        logging.info("synced %d skills to %s: %s", len(names), dest_root, names)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /opt/data/agentic-os-root && python3 -m pytest system/scripts/tests/test_hermes_skills_sync.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Run the real sync once and verify the live homes**

Run:
```bash
cd /opt/data/agentic-os-root && python3 system/scripts/hermes_skills_sync.py
ls /opt/data/home/.hermes/skills/agentic-os/
ls system/hermes_lite_home/skills/agentic-os/
tail -3 system/logs/hermes_skills_sync.log
```
Expected: both listings show all 12 skill names; log shows two `synced 12 skills` lines.

- [ ] **Step 6: Commit**

```bash
git add system/scripts/hermes_skills_sync.py system/scripts/tests/test_hermes_skills_sync.py
git commit -m "feat: sync OS-authored Claude Code skills into Hermes' skills/agentic-os/"
```

---

### Task 2: Nightly cron entry

**Files:**
- Modify: `system/crontab.active`

**Interfaces:**
- Consumes: `system/scripts/hermes_skills_sync.py` (Task 1), run as a plain script — no CLI args.

- [ ] **Step 1: Add the cron line**

Append to `system/crontab.active`, alongside the existing 21:30 MT `sync_workspace.py` line (skills sync runs 5 minutes after, so any newly-registered project skill from that sync is picked up same night):

```
35 21 * * * cd /opt/data/agentic-os-root && /usr/bin/python3 system/scripts/hermes_skills_sync.py >> system/logs/hermes_skills_sync.log 2>&1
```

- [ ] **Step 2: Verify crontab syntax**

Run: `crontab -l 2>/dev/null; cat system/crontab.active | crontab - --dry-run 2>&1 || python3 -c "print('manual review: crontab.active is applied via existing install mechanism, not crontab directly — confirm with system/scripts/ for the actual installer before assuming crontab -l reflects this file')"`

(If `system/crontab.active` is installed via a script rather than being the live crontab directly, follow that existing installer rather than running `crontab` by hand — check for a `system/scripts/*install*cron*` helper first.)

- [ ] **Step 3: Commit**

```bash
git add system/crontab.active
git commit -m "chore: schedule nightly hermes_skills_sync.py run"
```

---

### Task 3: Register Hermes in `system/manifest.json`

**Files:**
- Modify: `system/manifest.json`

**Interfaces:**
- Consumes: nothing new — this documents infrastructure that `network_coordinator`'s `inference_excluded_routes_via_hermes_omniroute` constraint and `engineering.lead`'s `hermes_and_ren_oversight` capability already reference by name but that has no entry of its own.

- [ ] **Step 1: Read the current manifest shape around the two existing references**

Run: `grep -n "inference_excluded_routes_via_hermes_omniroute\|hermes_and_ren_oversight" -B15 system/manifest.json`

Confirm whether `manifest.json` has any top-level key for non-agent infrastructure (e.g. an `"infrastructure"` array) or only `"agents"`. If none exists, add one — do not shoehorn Hermes into the `agents` array, since it has no SOUL.md, no persona, and `authority: advisory`/`external_action` semantics don't apply to it.

- [ ] **Step 2: Add the infrastructure entry**

Add (adjusting the exact key name to match whatever sibling top-level keys already exist, e.g. next to `"agents"`):

```json
"infrastructure": [
  {
    "id": "hermes",
    "path": "/opt/hermes",
    "purpose": "Inference CLI/harness (NousResearch hermes-agent). Wrapped by system/scripts/hermes_lite.py and system/scripts/hermes_route.sh; routes exclusively through the loopback OmniRoute proxy (127.0.0.1:20128), never a provider directly.",
    "homes": [
      "/opt/data/home/.hermes (interactive)",
      "system/hermes_lite_home (automation, gitignored except config.yaml)"
    ],
    "enabled_toolsets": ["hermes-cli"],
    "oversight": "engineering.lead (capability: hermes_and_ren_oversight)",
    "network_exemption": "loopback-only OmniRoute proxy; all other external network still gated by Ren per system/policies/global.md:145"
  }
]
```

- [ ] **Step 3: Validate JSON and re-run the drift check**

Run:
```bash
python3 -c "import json; json.load(open('system/manifest.json'))" && echo "valid JSON"
python3 system/scripts/architecture_audit.py --all
```
Expected: valid JSON; audit run completes (new entries here shouldn't trip any tenet check since it's additive documentation, not a new agent).

- [ ] **Step 4: Commit**

```bash
git add system/manifest.json
git commit -m "docs: register /opt/hermes as OS infrastructure in manifest.json"
```

---

## Self-Review

**Spec coverage:**
- "Share the tools/skills we've been creating with Hermes" → Task 1 (sync script + test) + Task 2 (cron).
- Prior conversation's "write the plan" for the phased rollout → Phase 1 (registration, Task 3) is fully planned here; Phases 2–4 are intentionally left as decisions, not tasks (see below) — planning them now would violate the no-placeholder rule, since each needs a human toolset choice this plan can't make.

**Placeholder scan:** No TBD/"add error handling"/"similar to Task N" — every step has real code or a real shell command. Task 2 Step 2 has a conditional instruction (find the installer) because I don't know if `crontab.active` is applied via `crontab <file` or a wrapper script — that's a genuine open fact to check at execution time, not a deferred design decision, so it's phrased as a concrete verification step rather than glossed over.

**Type consistency:** `sync_all(sources: list[Path], dest_roots: list[Path]) -> dict[str, list[str]]` and `collect_sources(...) -> list[Path]` are used identically in the test and the implementation.

---

## Deferred phases (not planned — need sign-off first)

From the earlier discussion, these remain open decisions for Elias (`engineering.lead`, `hermes_and_ren_oversight`) before they can be turned into a plan:

- **Phase 2 — toolset activation:** which of `web`/`browser`/`x_search`/`discord`/`homeassistant` to light up first, and whether each routes through a Ren-mediated adapter (required) or waits.
- **Phase 3 — self-modification governance:** whether `/opt/hermes/SOUL.md`'s auto-skill-creation-from-delegation rule (currently unimplemented) should be built at all, and if so whether it rides the `self_modify` SecOps gate or needs a documented exception, given Hermes sits outside `workspace/<project>`.
- **Phase 4 — `computer_use_tool` / `discord_tool`:** stays off until a per-action human approval step is designed (Hermes' existing `tools/approval.py` in "always ask" mode is the likely mechanism, not its smart auto-approve path).
