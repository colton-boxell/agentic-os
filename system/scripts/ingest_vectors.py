#!/usr/bin/python3
"""
ingest_vectors.py — Agentic OS shared document store ingestion.

Indexes SOUL.md, MEMORY.md, LEARNINGS.md, and career data files from all
registered agents into a SQLite FTS5 database at memory/vectors/index.db.

Keyword-based full-text search across all agent memory. Semantic embeddings
are deferred until dedicated inference capacity is available.

Usage:
    python3 ingest_vectors.py              # ingest all collections
    python3 ingest_vectors.py --collection agent_souls
    python3 ingest_vectors.py --dry-run    # show what would be ingested
    python3 ingest_vectors.py --query "instrumentation alberta" [--collection agent_memory]
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

_OS_ROOT     = Path(os.environ.get('OS_ROOT', os.environ.get('HERMES_HOME', '/opt/data') + '/agentic-os-root'))
VECTORS_DIR  = _OS_ROOT / 'memory' / 'vectors'
PROJECTS_DIR = _OS_ROOT / 'workspace'
DATA_DIR     = _OS_ROOT / 'data'
DB_PATH      = VECTORS_DIR / 'index.db'


def get_db() -> sqlite3.Connection:
    VECTORS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''
        CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(
            doc_id,
            collection,
            agent_id,
            project,
            doc_type,
            source_path,
            content,
            ingested_at,
            tokenize = "porter unicode61"
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS docs_meta (
            doc_id TEXT PRIMARY KEY,
            collection TEXT,
            agent_id TEXT,
            project TEXT,
            doc_type TEXT,
            source_path TEXT,
            ingested_at TEXT
        )
    ''')
    conn.commit()
    return conn


def doc_id(path: str, chunk_idx: int = 0) -> str:
    h = hashlib.md5(f"{path}:{chunk_idx}".encode()).hexdigest()[:12]
    return f"{Path(path).stem}_{h}"


def chunk_text(text: str, max_chars: int = 3000) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            break_at = text.rfind('\n', start + max_chars // 2, end)
            if break_at > start:
                end = break_at
        chunks.append(text[start:end])
        next_start = end - 300
        start = next_start if next_start > start else end  # guarantee forward progress
    return chunks


def ingest_file(conn, collection: str, path: Path, metadata: dict, dry_run: bool = False) -> int:
    if not path.exists():
        print(f"  SKIP (not found): {path}")
        return 0
    text = path.read_text(encoding='utf-8', errors='ignore').strip()
    if not text:
        print(f"  SKIP (empty): {path}")
        return 0
    chunks = chunk_text(text)
    if dry_run:
        print(f"  WOULD ingest: {path} ({len(chunks)} chunks, {len(text)} chars)")
        return len(chunks)
    now = datetime.utcnow().isoformat()
    for i, chunk in enumerate(chunks):
        did = doc_id(str(path), i)
        conn.execute('DELETE FROM docs WHERE doc_id = ?', (did,))
        conn.execute('DELETE FROM docs_meta WHERE doc_id = ?', (did,))
        conn.execute(
            'INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)',
            (did, collection, metadata.get('agent',''), metadata.get('project',''),
             metadata.get('doc_type',''), str(path), chunk, now)
        )
        conn.execute(
            'INSERT INTO docs_meta VALUES (?,?,?,?,?,?,?)',
            (did, collection, metadata.get('agent',''), metadata.get('project',''),
             metadata.get('doc_type',''), str(path), now)
        )
    conn.commit()
    print(f"  OK: {path} ({len(chunks)} chunks)")
    return len(chunks)


def _load_manifest() -> dict:
    manifest_path = _OS_ROOT / 'system' / 'manifest.json'
    return json.load(open(manifest_path))


def ingest_agent_souls(conn, dry_run=False):
    print("\n[agent_souls] Ingesting SOUL.md files...")
    agents = _load_manifest().get('agents', {})
    count = 0
    for agent_id, cfg in agents.items():
        soul_path = cfg.get('soul')
        if not soul_path:
            continue
        meta = {'agent': agent_id, 'project': cfg.get('project', ''), 'doc_type': 'soul'}
        count += ingest_file(conn, 'agent_souls', Path(soul_path), meta, dry_run)
    print(f"[agent_souls] Done — {count} chunks")
    return count


def ingest_agent_memory(conn, dry_run=False):
    print("\n[agent_memory] Ingesting MEMORY.md and LEARNINGS.md files...")
    agents = _load_manifest().get('agents', {})
    count = 0
    for agent_id, cfg in agents.items():
        memory_path = cfg.get('memory')
        if not memory_path:
            continue
        project = cfg.get('project', '')
        meta_base = {'agent': agent_id, 'project': project}
        count += ingest_file(conn, 'agent_memory', Path(memory_path),
                             {**meta_base, 'doc_type': 'memory'}, dry_run)
        # consolidated store: memory/agents/<id>.md, <id>.learnings.md, <id>.lessons.md
        base = Path(memory_path).with_suffix('')  # drop trailing .md
        for suffix, dt in (('.learnings.md', 'learnings'), ('.lessons.md', 'lessons')):
            count += ingest_file(conn, 'agent_memory', Path(str(base) + suffix),
                                 {**meta_base, 'doc_type': dt}, dry_run)
    print(f"[agent_memory] Done — {count} chunks")
    return count


def ingest_career_postings(conn, dry_run=False):
    print("\n[career_postings] Ingesting top_roles_*.md files...")
    count = 0
    for f in sorted((DATA_DIR / 'career').glob('top_roles_*.md')):
        if 'today' in f.name:
            continue
        date_str = f.stem.replace('top_roles_', '')
        count += ingest_file(conn, 'career_postings', f, {
            'agent': 'career.priya', 'project': 'career',
            'doc_type': 'job_postings', 'search_date': date_str,
        }, dry_run)
    print(f"[career_postings] Done — {count} chunks")
    return count


def _agent_id_from_filename(name: str) -> str:
    """Infer agent_id from filename prefix (e.g. 'james_foo.md' -> 'research.james')."""
    stem = Path(name).stem.split('.')[0]  # strip .abstract suffix too
    for prefix in ('james', 'victoria', 'marcus', 'sophia', 'alex', 'dana'):
        if stem.startswith(f'{prefix}_') or stem == prefix:
            return f'research.{prefix}'
    return 'research.synthesis'


def _agent_id_from_abstract_frontmatter(path: Path) -> str:
    """Parse the 'agent:' field from YAML frontmatter of an .abstract.md file."""
    try:
        text = path.read_text(encoding='utf-8', errors='ignore')
        if text.startswith('---'):
            end = text.find('---', 3)
            if end > 0:
                for line in text[3:end].splitlines():
                    if line.startswith('agent:'):
                        return line.split(':', 1)[1].strip()
    except Exception:
        pass
    return _agent_id_from_filename(path.name)


def ingest_research(conn, dry_run=False):
    print("\n[research] Ingesting research synthesis outputs...")
    research_dir = DATA_DIR / 'research'
    count = 0
    for f in sorted(research_dir.rglob('*.md')):
        if f.name.endswith('.abstract.md'):
            # Sidecar abstracts — parse agent_id from frontmatter
            agent_id = _agent_id_from_abstract_frontmatter(f)
            count += ingest_file(conn, 'research', f, {
                'agent': agent_id, 'project': 'research_synthesis', 'doc_type': 'abstract',
            }, dry_run)
        else:
            agent_id = _agent_id_from_filename(f.name)
            count += ingest_file(conn, 'research', f, {
                'agent': agent_id, 'project': 'research_synthesis', 'doc_type': 'research',
            }, dry_run)
    print(f"[research] Done — {count} chunks")
    return count


COLLECTIONS = {
    'agent_souls':     ingest_agent_souls,
    'agent_memory':    ingest_agent_memory,
    'career_postings': ingest_career_postings,
    'research':        ingest_research,
}


def run_query(conn, query: str, collection: str = None, n: int = 5):
    where = f"AND collection = '{collection}'" if collection else ""
    rows = conn.execute(f'''
        SELECT collection, agent_id, doc_type, source_path,
               snippet(docs, 6, "[", "]", "...", 30) as excerpt
        FROM docs
        WHERE docs MATCH ?
        {where}
        ORDER BY rank
        LIMIT ?
    ''', (query, n)).fetchall()
    if not rows:
        print("No results found.")
        return
    for i, (col, agent, dtype, src, excerpt) in enumerate(rows):
        print(f"\n--- Result {i+1} [{col} / {agent} / {dtype}] ---")
        print(f"Source: {src}")
        print(f"Excerpt: {excerpt}")


def main():
    parser = argparse.ArgumentParser(description='Agentic OS vector store ingestion and query')
    parser.add_argument('--collection', choices=list(COLLECTIONS), help='Target a single collection')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--query', help='Search query to run against the index')
    parser.add_argument('--results', type=int, default=5, help='Number of results to return')
    args = parser.parse_args()

    conn = get_db()

    if args.query:
        run_query(conn, args.query, args.collection, args.results)
        return

    started = datetime.now()
    targets = {args.collection: COLLECTIONS[args.collection]} if args.collection else COLLECTIONS
    total = sum(fn(conn, args.dry_run) for fn in targets.values())
    elapsed = (datetime.now() - started).total_seconds()
    status = "DRY RUN" if args.dry_run else "COMPLETE"
    print(f"\n[ingest_vectors] {status} — {total} total chunks in {elapsed:.1f}s")
    print(f"[ingest_vectors] Index: {DB_PATH} ({DB_PATH.stat().st_size // 1024} KB)" if not args.dry_run and DB_PATH.exists() else "")


if __name__ == '__main__':
    # single-instance guard: cron and Vera triggers must not overlap
    import fcntl
    _lock_dir = Path('/opt/data/agentic-os-root/system/locks')
    _lock_dir.mkdir(parents=True, exist_ok=True)
    _lock_fh = open(_lock_dir / 'ingest_vectors.lock', 'w')
    try:
        fcntl.flock(_lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('[ingest_vectors] another instance is running — skipping this run')
        sys.exit(0)
    main()
