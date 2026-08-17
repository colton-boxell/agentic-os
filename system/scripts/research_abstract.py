#!/usr/bin/env python3
"""
research_abstract.py — Generate FTS5-optimised abstracts for research agent outputs.

For each markdown file in data/research/ (or a specified path), calls the
Claude API (claude-sonnet-4-6 with adaptive thinking) to produce a structured
3-sentence abstract, then writes a YAML-frontmatter sidecar:
    <original_name>.abstract.md

Usage:
    python3 research_abstract.py path/to/file.md          # single file
    python3 research_abstract.py --all                     # all in data/research/
    python3 research_abstract.py --all --dry-run           # show what would run
    python3 research_abstract.py path/to/file.md --dry-run
"""

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

_OS_ROOT    = Path(os.environ.get('OS_ROOT', os.environ.get('HERMES_HOME', '/opt/data') + '/agentic-os-root'))
DATA_RESEARCH = _OS_ROOT / 'data' / 'research'

ABSTRACT_PROMPT = """Generate a structured 3-sentence abstract for FTS5 indexing. Include:
(1) topic/domain — what this document covers and its primary subject area,
(2) key insight or finding — the most important conclusion, recommendation, or technical detail,
(3) commercial relevance — how this connects to revenue, product positioning, or strategic value.

Be specific, not generic. Do not use hedging phrases like "this document discusses". Return only the abstract text — no headings, no bullet points, no preamble."""


def infer_agent_id(filename: str) -> str:
    """Infer agent_id from filename prefix (e.g. 'james_foo.md' -> 'engineering.editor').
    victoria/marcus/sophia/dana were cut in the 2026-08-16 org prune — no longer
    have an agent to attribute to."""
    stem = Path(filename).stem
    for prefix, agent_id in (('james', 'engineering.editor'), ('alex', 'sales.social')):
        if stem.startswith(f'{prefix}_') or stem == prefix:
            return agent_id
    return 'research.unknown'


def generate_abstract(client: anthropic.Anthropic, text: str) -> str:
    """Call claude-sonnet-4-6 with adaptive thinking to generate a 3-sentence abstract."""
    # Truncate to ~8000 chars to stay well within token budget for synthesis docs
    truncated = text[:8000] if len(text) > 8000 else text

    response = client.messages.create(
        model='claude-sonnet-4-6',
        max_tokens=1024,
        thinking={
            'type': 'adaptive',
        },
        messages=[
            {
                'role': 'user',
                'content': f"{ABSTRACT_PROMPT}\n\n---\n\n{truncated}",
            }
        ],
    )

    # Extract text from response (thinking blocks come first, then text)
    for block in response.content:
        if block.type == 'text':
            return block.text.strip()

    raise ValueError("No text block in Claude response")


def write_abstract_sidecar(source_path: Path, abstract: str, agent_id: str) -> Path:
    """Write a YAML-frontmatter sidecar file next to the resolved source."""
    # Write sidecar next to the *real* file (resolving symlinks)
    real_source = source_path.resolve()
    sidecar_path = real_source.parent / f'{real_source.stem}.abstract.md'

    date_str = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')
    content = f"""---
agent: {agent_id}
source: {real_source.name}
date: {date_str}
abstract: |
  {abstract.replace(chr(10), chr(10) + '  ')}
---

{abstract}
"""
    sidecar_path.write_text(content, encoding='utf-8')
    return sidecar_path


def process_file(client: anthropic.Anthropic | None, path: Path, dry_run: bool) -> bool:
    """Process a single markdown file. Returns True on success."""
    if path.name.endswith('.abstract.md'):
        print(f"  SKIP (already abstract): {path.name}")
        return False

    if not path.exists():
        print(f"  SKIP (broken symlink): {path}")
        return False

    agent_id = infer_agent_id(path.name)

    if dry_run:
        text = path.read_text(encoding='utf-8', errors='ignore')
        print(f"  WOULD abstract: {path.name}  ({len(text)} chars)  agent={agent_id}")
        return True

    print(f"  Abstracting: {path.name}  agent={agent_id} ...", end='', flush=True)
    text = path.read_text(encoding='utf-8', errors='ignore').strip()
    if not text:
        print('  SKIP (empty)')
        return False

    abstract = generate_abstract(client, text)
    sidecar = write_abstract_sidecar(path, abstract, agent_id)
    print(f" -> {sidecar.name}")
    return True


def main():
    parser = argparse.ArgumentParser(description='Generate FTS5 abstracts for research agent outputs')
    parser.add_argument('file', nargs='?', help='Single markdown file to process')
    parser.add_argument('--all', action='store_true', help=f'Process all .md files in {DATA_RESEARCH}')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be processed without calling the API')
    args = parser.parse_args()

    if not args.file and not args.all:
        parser.error('Provide a file path or use --all')

    client = None if args.dry_run else anthropic.Anthropic()

    if args.all:
        files = sorted(p for p in DATA_RESEARCH.glob('*.md') if not p.name.endswith('.abstract.md'))
        print(f"[research_abstract] {'DRY RUN — ' if args.dry_run else ''}Processing {len(files)} files in {DATA_RESEARCH}")
        processed = sum(process_file(client, f, args.dry_run) for f in files)
        print(f"[research_abstract] Done — {processed} files {'would be ' if args.dry_run else ''}processed")
    else:
        path = Path(args.file)
        print(f"[research_abstract] {'DRY RUN — ' if args.dry_run else ''}Processing {path}")
        process_file(client, path, args.dry_run)


if __name__ == '__main__':
    main()
