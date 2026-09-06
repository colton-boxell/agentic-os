#!/usr/bin/env python3
"""backfill_chinook_titles.py — one-shot repair for the daily posts written
before chinook_daily.py's extract_title_and_body()/make_description() fix
(see LEARNINGS.md and the "duplicate headline" plan item).

Two independent bugs fixed per-file, only where present:
  1. Fallback title "Chinook Brief" — the model's bare (non-"# ") headline
     line was left stuck in the body instead of being promoted to `title`.
  2. Deck/body duplication — `description` is a (possibly 280-char-truncated,
     sometimes multi-line) copy of the body's first paragraph, which then
     also renders as the article's opening paragraph.

Idempotent and safe to re-run: a file with a real title and no duplicated
lede is left byte-for-byte alone. Defaults to a dry run (prints a diff-ish
summary); pass --write to apply.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import chinook_daily as cd

DAILY_DIR = cd.DAILY_DIR

_TITLE_RE = re.compile(r'^title:\s*"(.*)"\s*$', re.MULTILINE)
_DESC_RE = re.compile(r'^description:\s*"(.*?)"\s*$', re.MULTILINE | re.DOTALL)


def _normalize(s: str) -> str:
    return " ".join(s.replace("\\\"", '"').split())


def repair(text: str) -> tuple[str, bool]:
    """Returns (new_text, changed)."""
    head, fm, body = text.split("---\n", 2)
    body = body.strip("\n")

    old_title_m = _TITLE_RE.search(fm)
    old_title = old_title_m.group(1).replace('\\"', '"') if old_title_m else None
    old_desc_m = _DESC_RE.search(fm)
    old_desc = _normalize(old_desc_m.group(1)) if old_desc_m else None

    new_title, stripped_body = old_title, body
    if old_title == "Chinook Brief":
        recovered_title, recovered_body = cd.extract_title_and_body(body)
        if recovered_title != "Chinook Brief":
            new_title, stripped_body = recovered_title, recovered_body

    # Some early posts (2026-08-22) carry a genuinely hand-distinct
    # description that is *not* a copy of the body's lede — only touch
    # description/body when the old description actually is the lede
    # (exactly, or truncated with "..."/"…"), never blindly overwrite a
    # deliberately different deck. Old descriptions from before the title
    # fix glued "<title>\n<lede>" together (title != old_title only when a
    # fallback title got recovered above), so check against that combined
    # form too, not just the title-free candidate.
    candidate_desc = cd.make_description(stripped_body)
    combined_candidate = f"{new_title} {candidate_desc}" if new_title != old_title else candidate_desc
    is_duplicate_lede = bool(old_desc) and (
        _normalize(old_desc)[:60] == candidate_desc[:60]
        or _normalize(old_desc)[:60] == combined_candidate[:60]
    )

    new_desc = candidate_desc if is_duplicate_lede else old_desc
    final_body = cd.strip_lede(stripped_body) if is_duplicate_lede else stripped_body

    changed = (new_title != old_title) or (new_desc != old_desc) or (final_body != body)
    if not changed:
        return text, False

    new_fm = fm
    new_fm = _TITLE_RE.sub(f'title: "{cd.yaml_escape(new_title)}"', new_fm, count=1)
    if old_desc_m:
        new_fm = _DESC_RE.sub(f'description: "{cd.yaml_escape(new_desc)}"', new_fm, count=1)
    return head + "---\n" + new_fm + "---\n\n" + final_body + "\n", True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="apply changes (default: dry run)")
    args = ap.parse_args()

    touched = 0
    for path in sorted(DAILY_DIR.glob("*.md")):
        text = path.read_text()
        new_text, changed = repair(text)
        if not changed:
            print(f"[backfill] {path.name}: no change")
            continue
        touched += 1
        print(f"[backfill] {path.name}: {'WRITE' if args.write else 'would write'} changes")
        if args.write:
            path.write_text(new_text)

    print(f"[backfill] {touched} file(s) {'updated' if args.write else 'need updating (dry run)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
