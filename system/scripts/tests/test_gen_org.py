import json
import os
import importlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

import sync_workspace as sw
import gen_org


# ---------------------------------------------------------------------------
# Helpers — point both modules at a throwaway OS root and reload their globals.
# ---------------------------------------------------------------------------
def _retarget(root):
    """Re-point the module-level path globals in both scripts at `root`."""
    root = str(root)
    os.environ["OS_ROOT"] = root

    sw.ROOT = root
    sw.WORKSPACE = os.path.join(root, "workspace")
    sw.DATA_DIR = os.path.join(root, "data")
    sw.AGENTS_DIR = os.path.join(root, "agents")
    sw.MANIFEST_PATH = os.path.join(root, "system", "manifest.json")
    sw.MEMORY_AGENTS_DIR = os.path.join(root, "memory", "agents")
    sw.LOG_PATH = os.path.join(root, "system", "logs", "sync_workspace.log")
    sw.PENDING_PATH = os.path.join(root, "system", "pending_registration.json")

    gen_org.ROOT = root
    gen_org.MANIFEST_PATH = os.path.join(root, "system", "manifest.json")
    gen_org.ORG_PATH = os.path.join(root, "ORG.md")
    gen_org.LOG_PATH = os.path.join(root, "system", "logs", "gen_org.log")


def _make_root(tmp_path):
    root = tmp_path / "agentic-os-root"
    (root / "workspace").mkdir(parents=True)
    (root / "system" / "logs").mkdir(parents=True)
    (root / "memory" / "agents").mkdir(parents=True)
    (root / "system" / "manifest.json").write_text(
        json.dumps({"agents": {}, "data_domains": {}}) + "\n"
    )
    _retarget(root)
    return root


def _write_project(root, name, yaml_text):
    pdir = root / "workspace" / name
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "PROJECT.yaml").write_text(yaml_text)
    return pdir


def _run_sync():
    # sync_workspace.main() uses the module globals we retargeted.
    return sw.main()


def _read_manifest(root):
    return json.loads((root / "system" / "manifest.json").read_text())


# ---------------------------------------------------------------------------
# Field passthrough
# ---------------------------------------------------------------------------
def test_all_five_fields_pass_through(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\n"
        "agent_id: quant.desk\n"
        "name: Quant Desk\n"
        "category: business\n"
        "division: quant\n"
        "reports_to: engineering.lead\n"
        "persona: Ada Quant\n"
        "invoke:\n"
        "  prompt: SOUL.md\n",
    )
    assert _run_sync() == 0
    entry = _read_manifest(root)["agents"]["quant.desk"]
    assert entry["category"] == "business"
    assert entry["division"] == "quant"
    assert entry["reports_to"] == "engineering.lead"
    assert entry["persona"] == "Ada Quant"
    assert entry["invoke"] == {"prompt": "SOUL.md"}


def test_multi_agent_fields_pass_through(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "eng",
        "name: eng\n"
        "agents:\n"
        "  - agent_id: engineering.lead\n"
        "    name: Elias Kovac\n"
        "    category: business\n"
        "    division: engineering\n"
        "    reports_to: board\n"
        "    persona: Elias Kovac\n"
        "    invoke:\n"
        "      prompt: lead/SOUL.md\n"
        "  - agent_id: engineering.automation\n"
        "    name: Ruby Tran\n"
        "    category: business\n"
        "    division: engineering\n"
        "    reports_to: engineering.lead\n"
        "    persona: Ruby Tran\n"
        "    invoke:\n"
        "      prompt: automation/SOUL.md\n",
    )
    assert _run_sync() == 0
    agents = _read_manifest(root)["agents"]
    assert agents["engineering.lead"]["reports_to"] == "board"
    assert agents["engineering.automation"]["reports_to"] == "engineering.lead"
    assert agents["engineering.automation"]["division"] == "engineering"


# ---------------------------------------------------------------------------
# Defaults for legacy projects
# ---------------------------------------------------------------------------
def test_legacy_project_defaults(tmp_path):
    root = _make_root(tmp_path)
    # No org fields at all — a pre-schema PROJECT.yaml.
    _write_project(
        root,
        "legacy",
        "name: legacy\n"
        "agent_id: legacy.agent\n"
        "name: Legacy Agent\n",
    )
    assert _run_sync() == 0
    entry = _read_manifest(root)["agents"]["legacy.agent"]
    assert entry["category"] == "home"
    assert entry["reports_to"] == "board"
    # Optional fields stay absent — no fabricated division/persona/invoke.
    assert "division" not in entry
    assert "invoke" not in entry


def test_existing_manifest_agent_without_project_gets_defaults_in_org(tmp_path):
    root = _make_root(tmp_path)
    # Agent that lives only in the manifest (no workspace PROJECT.yaml).
    manifest = _read_manifest(root)
    manifest["agents"]["executive.chief_of_staff"] = {
        "name": "Daily Brief",
        "status": "active",
    }
    (root / "system" / "manifest.json").write_text(json.dumps(manifest) + "\n")
    # gen_org must default category/reports_to when rendering, never crash.
    content = gen_org.generate()
    assert "executive.chief_of_staff" in content
    assert "home" in content  # defaulted category appears in the roster
    assert "board" in content


# ---------------------------------------------------------------------------
# Idempotency of passthrough
# ---------------------------------------------------------------------------
def test_sync_idempotent_second_run_no_change(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\n"
        "agent_id: quant.desk\n"
        "name: Quant Desk\n"
        "category: business\n"
        "division: quant\n"
        "persona: Ada Quant\n",
    )
    assert _run_sync() == 0
    first = (root / "system" / "manifest.json").read_text()
    assert _run_sync() == 0
    second = (root / "system" / "manifest.json").read_text()
    assert first == second


# ---------------------------------------------------------------------------
# Deterministic regeneration
# ---------------------------------------------------------------------------
def test_gen_org_deterministic(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\n"
        "agent_id: quant.desk\n"
        "name: Quant Desk\n"
        "category: business\n"
        "division: quant\n"
        "persona: Ada Quant\n"
        "invoke:\n"
        "  prompt: SOUL.md\n",
    )
    _write_project(
        root,
        "home_thing",
        "name: home_thing\n"
        "agent_id: home.thing\n"
        "name: Home Thing\n",
    )
    assert _run_sync() == 0
    assert gen_org.main(["gen_org.py"]) == 0
    first = (root / "ORG.md").read_text()
    assert gen_org.main(["gen_org.py"]) == 0
    second = (root / "ORG.md").read_text()
    assert first == second
    # Grouping is present.
    assert "## 1. Org Chart" in first
    assert "### business" in first
    assert "### home" in first
    assert "## 2. Persona Roster" in first
    assert "## 3. Automations Inventory" in first


def test_gen_org_lists_every_agent(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "a",
        "name: a\nagent_id: a.one\nname: A One\ncategory: business\ndivision: alpha\n",
    )
    _write_project(
        root,
        "b",
        "name: b\nagent_id: b.two\nname: B Two\n",
    )
    assert _run_sync() == 0
    assert gen_org.main(["gen_org.py"]) == 0
    content = (root / "ORG.md").read_text()
    assert "a.one" in content
    assert "b.two" in content


def test_gen_org_automations_inventory(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "sched",
        "name: sched\n"
        "agent_id: sched.job\n"
        "name: Sched Job\n"
        "category: business\n"
        "division: ops\n"
        "schedule: '0 6 * * *'\n"
        "script: /opt/data/agentic-os-root/workspace/scripts/sched.sh\n",
    )
    assert _run_sync() == 0
    assert gen_org.main(["gen_org.py"]) == 0
    content = (root / "ORG.md").read_text()
    assert "0 6 * * *" in content
    assert "sched.sh" in content
    assert "ops" in content


# ---------------------------------------------------------------------------
# --check behavior
# ---------------------------------------------------------------------------
def test_check_passes_after_regen(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\nagent_id: quant.desk\nname: Quant Desk\ncategory: business\ndivision: quant\n",
    )
    assert _run_sync() == 0
    assert gen_org.main(["gen_org.py"]) == 0
    assert gen_org.main(["gen_org.py", "--check"]) == 0


def test_check_fails_on_manual_tweak(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\nagent_id: quant.desk\nname: Quant Desk\ncategory: business\ndivision: quant\n",
    )
    assert _run_sync() == 0
    assert gen_org.main(["gen_org.py"]) == 0
    org = root / "ORG.md"
    org.write_text(org.read_text() + "\nMANUAL EDIT\n")
    assert gen_org.main(["gen_org.py", "--check"]) != 0


def test_check_fails_when_org_missing(tmp_path):
    root = _make_root(tmp_path)
    _write_project(
        root,
        "quant",
        "name: quant\nagent_id: quant.desk\nname: Quant Desk\n",
    )
    assert _run_sync() == 0
    # Never generated ORG.md.
    assert gen_org.main(["gen_org.py", "--check"]) != 0
