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
import os
import shutil
import sys
from pathlib import Path

OS_ROOT = Path(__file__).resolve().parents[2]
REPO_SKILLS_DIR = OS_ROOT / ".claude" / "skills"
HERMES_HOME = Path(os.environ.get("HERMES_HOME", "/opt/data"))
USER_SKILLS_DIR = Path("/opt/data/home/.claude/skills")
USER_ALLOWLIST = [
    "calendar-sync-ops",
    "career-market-intel",
    "internal-service-integration",
    "telegram-daemon-ops",
]
DEST_ROOTS = [
    HERMES_HOME / "skills",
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
