"""test_hermes_skills_sync.py — verifies the one-way OS-skills -> Hermes sync.

Covers: initial sync creates the agentic-os/ namespace with the right skill
dirs; re-sync after editing a source file updates the copy; re-sync after
removing a source skill removes the stale copy (this is the main risk of
the wipe-and-recopy design — prove it actually wipes).
"""
import importlib
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import hermes_skills_sync  # noqa: E402
from hermes_skills_sync import collect_sources, sync_all  # noqa: E402


def test_dest_roots_resolve_against_real_hermes_home(monkeypatch):
    """Regression test for the Path.home()-under-cron / wrong-HERMES_HOME bug:
    DEST_ROOTS[0] and USER_SKILLS_DIR must be absolute, HOME-independent paths
    anchored on HERMES_HOME (env override or the /opt/data default), not on
    Path.home() (which resolves differently under cron)."""
    monkeypatch.setenv("HERMES_HOME", "/custom/hermes/home")
    mod = importlib.reload(hermes_skills_sync)
    assert mod.HERMES_HOME == Path("/custom/hermes/home")
    assert mod.USER_SKILLS_DIR == Path("/opt/data/home/.claude/skills")
    assert mod.DEST_ROOTS[0] == Path("/custom/hermes/home") / "skills"

    monkeypatch.delenv("HERMES_HOME", raising=False)
    mod = importlib.reload(hermes_skills_sync)
    assert mod.HERMES_HOME == Path("/opt/data")
    assert mod.USER_SKILLS_DIR == Path("/opt/data/home/.claude/skills")
    assert mod.DEST_ROOTS[0] == Path("/opt/data/skills")

    # leave the module in its default (no-env) state for other tests
    importlib.reload(hermes_skills_sync)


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
