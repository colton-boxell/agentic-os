#!/opt/hermes/.venv/bin/python3
"""
Agentic OS MCP Server — stdio transport.

Exposes the agent registry, vector index, system logs, and session buffers
to any MCP-compatible client (Hermes, Claude Code, etc.).

Register with Hermes:
    hermes mcp add agentic-os --command /opt/data/agentic-os-root/system/mcp_server.py

Tools exposed:
    list_agents            — all agents from manifest.json
    get_agent              — single agent detail by id
    query_memory           — FTS5 keyword search across all agent memory
    get_logs               — tail a system log file
    list_project_skills    — list installed Claude Code skills for a workspace project
    list_data_files        — list files in a data domain
    read_data_file         — read a specific data file
    session_create         — create a short-term session buffer
    session_write          — append context to an active session
    session_read           — read current session context
    session_list           — list active sessions
"""

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import os as _os
OS_ROOT   = Path(_os.environ.get('OS_ROOT', _os.environ.get('HERMES_HOME', '/opt/data') + '/agentic-os-root'))
MANIFEST  = OS_ROOT / 'system' / 'manifest.json'
LOGS_DIR  = OS_ROOT / 'system' / 'logs'
DATA_DIR  = OS_ROOT / 'data'
MEM_DIR   = OS_ROOT / 'memory'
ST_DIR    = MEM_DIR / 'short-term'
LT_DIR    = MEM_DIR / 'long-term'
DB_PATH   = MEM_DIR / 'vectors' / 'index.db'

mcp = FastMCP('agentic-os')


def _load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def _get_db() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


# ── Agent Registry ────────────────────────────────────────────────────────────

@mcp.tool()
def list_agents(project: str = '') -> str:
    """
    List all registered agents in the Agentic OS.
    Optionally filter by project name (website_leads, finance, research, system).
    """
    manifest = _load_manifest()
    agents = manifest.get('agents', {})
    if project:
        agents = {k: v for k, v in agents.items() if v.get('project') == project}
    rows = []
    for agent_id, cfg in agents.items():
        rows.append(
            f"{agent_id} | {cfg.get('name','?')} | {cfg.get('role','?')} | status:{cfg.get('status','?')}"
        )
    return '\n'.join(rows) if rows else 'No agents found.'


@mcp.tool()
def get_agent(agent_id: str) -> str:
    """
    Get full configuration for a specific agent by id.
    Example ids: finance.cfo, sales.social, executive.chief_of_staff
    """
    manifest = _load_manifest()
    agent = manifest.get('agents', {}).get(agent_id)
    if not agent:
        return f"Agent '{agent_id}' not found. Use list_agents() to see valid ids."
    soul_path = agent.get('soul')
    soul_preview = ''
    if soul_path and Path(soul_path).exists():
        soul_text = Path(soul_path).read_text()
        soul_preview = soul_text[:800] + ('...' if len(soul_text) > 800 else '')
    return json.dumps({**agent, 'soul_preview': soul_preview}, indent=2)


# ── Memory & Vector Index ─────────────────────────────────────────────────────

@mcp.tool()
def query_memory(query: str, collection: str = '', n_results: int = 5) -> str:
    """
    Full-text keyword search across all agent memory, souls, and research.
    Collections: agent_souls, agent_memory, research (leave blank for all).
    Returns ranked excerpts with source attribution.
    """
    if not DB_PATH.exists():
        return 'Vector index not found. Run ingest_vectors.py to build it.'
    conn = _get_db()
    where = f"AND collection = '{collection}'" if collection else ''
    try:
        rows = conn.execute(f'''
            SELECT collection, agent_id, doc_type, source_path,
                   snippet(docs, 6, "[", "]", "...", 40) as excerpt
            FROM docs WHERE docs MATCH ?
            {where}
            ORDER BY rank LIMIT ?
        ''', (query, n_results)).fetchall()
    except sqlite3.OperationalError as e:
        return f'Query error: {e}'
    if not rows:
        return 'No results found.'
    out = []
    for i, (col, agent, dtype, src, excerpt) in enumerate(rows):
        out.append(f'[{i+1}] {col}/{agent}/{dtype}\n    Source: {src}\n    {excerpt}')
    return '\n\n'.join(out)


# ── System Logs ───────────────────────────────────────────────────────────────

@mcp.tool()
def get_logs(job: str = 'daily_brief', lines: int = 50) -> str:
    """
    Tail a system log file.
    Jobs: daily_brief, ingest_vectors, sync_workspace
    """
    log_file = LOGS_DIR / f'{job}.log'
    if not log_file.exists():
        available = [f.stem for f in LOGS_DIR.glob('*.log')]
        return f"Log '{job}.log' not found. Available: {available}"
    all_lines = log_file.read_text().splitlines()
    tail = all_lines[-lines:]
    return f'--- {log_file} (last {len(tail)} lines) ---\n' + '\n'.join(tail)


@mcp.tool()
def get_system_status() -> str:
    """
    Summary of the Agentic OS: agent count, index size, recent log activity,
    and last run time for each scheduled job.
    """
    manifest = _load_manifest()
    agent_count = len(manifest.get('agents', {}))
    index_size = f'{DB_PATH.stat().st_size // 1024} KB' if DB_PATH.exists() else 'not built'

    log_summary = []
    for log_file in sorted(LOGS_DIR.glob('*.log')):
        stat = log_file.stat()
        mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        size_kb = stat.st_size // 1024
        lines = log_file.read_text().splitlines()
        last_line = lines[-1] if lines else '(empty)'
        log_summary.append(f'  {log_file.stem}: last_modified={mtime} size={size_kb}KB\n    last_entry: {last_line[:120]}')

    sessions = list(ST_DIR.glob('*/')) if ST_DIR.exists() else []

    return '\n'.join([
        f'Agentic OS — System Status ({datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")})',
        f'Agents registered: {agent_count}',
        f'Vector index: {index_size}',
        f'Active sessions: {len(sessions)}',
        '',
        'Scheduled job logs:',
        *log_summary,
    ])


# ── Skills ────────────────────────────────────────────────────────────────────

_PROJECT_NAME_RE = re.compile(r'^[A-Za-z0-9_-]+$')


@mcp.tool()
def list_project_skills(project: str) -> str:
    """
    List Claude Code skills installed for a workspace project (its
    .claude/skills/ directory), with each skill's description from SKILL.md.
    Example: project='research_synthesis'
    """
    if not _PROJECT_NAME_RE.fullmatch(project):
        return "Invalid project name."
    workspace_root = (OS_ROOT / 'workspace').resolve()
    project_root = (workspace_root / project).resolve()
    try:
        project_root.relative_to(workspace_root)
    except ValueError:
        return "Invalid project name."
    skills_dir = project_root / '.claude' / 'skills'
    if not skills_dir.exists():
        return f"No skills installed for project '{project}' ({skills_dir} not found)."
    rows = []
    for entry in sorted(skills_dir.iterdir()):
        skill_md = entry / 'SKILL.md' if entry.is_dir() else None
        if skill_md and skill_md.exists():
            # Symlinked skill dirs legitimately resolve outside skills_dir
            # (e.g. ../../.agents/skills/<name>) but must stay inside the
            # project root — reject anything that escapes further.
            try:
                skill_md.resolve().relative_to(project_root)
            except ValueError:
                continue
            text = skill_md.read_text(encoding='utf-8', errors='ignore')
            desc = ''
            for line in text.splitlines():
                if line.strip().startswith('description:'):
                    desc = line.split(':', 1)[1].strip()
                    break
            rows.append(f'{entry.name}: {desc}')
        elif entry.is_symlink() or entry.is_dir():
            rows.append(entry.name)
    return '\n'.join(rows) if rows else f"No skills installed for project '{project}'."


# ── Data Layer ────────────────────────────────────────────────────────────────

@mcp.tool()
def list_data_files(domain: str = 'finance') -> str:
    """
    List files in a data domain.
    Domains: finance, research, sales, website_leads
    """
    domain_path = DATA_DIR / domain
    if not domain_path.exists():
        return f"Domain '{domain}' not found. Available: {[d.name for d in DATA_DIR.iterdir() if d.is_dir()]}"
    files = sorted(domain_path.rglob('*'))
    rows = []
    for f in files:
        if f.is_file():
            mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).strftime('%Y-%m-%d %H:%M')
            rows.append(f'{f.relative_to(DATA_DIR)}  ({f.stat().st_size // 1024}KB, {mtime})')
    return '\n'.join(rows) if rows else f'No files in {domain}.'


@mcp.tool()
def read_data_file(domain: str, filename: str, max_chars: int = 4000) -> str:
    """
    Read a file from the data layer.
    Example: domain='finance', filename='stream_ledger.csv'
    """
    file_path = DATA_DIR / domain / filename
    if not file_path.exists():
        return f"File not found: data/{domain}/{filename}"
    text = file_path.read_text(encoding='utf-8', errors='ignore')
    if len(text) > max_chars:
        return text[:max_chars] + f'\n\n[truncated — {len(text)} total chars]'
    return text


# ── Session Manager ───────────────────────────────────────────────────────────

@mcp.tool()
def session_create(name: str, description: str = '') -> str:
    """
    Create a new short-term session buffer for multi-agent coordination.
    Returns the session id. Use session_write() to add context.
    """
    ts = datetime.now(tz=timezone.utc).strftime('%Y%m%dT%H%M%S')
    session_id = f'{ts}_{name.lower().replace(" ", "_")}'
    session_dir = ST_DIR / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        'session_id': session_id,
        'name': name,
        'description': description,
        'created': datetime.now(tz=timezone.utc).isoformat(),
        'entries': [],
    }
    (session_dir / 'meta.json').write_text(json.dumps(meta, indent=2))
    (session_dir / 'context.md').write_text(f'# Session: {name}\n\n{description}\n\n---\n\n')
    return f'Session created: {session_id}'


@mcp.tool()
def session_write(session_id: str, agent_id: str, content: str) -> str:
    """
    Append context from an agent to an active session buffer.
    """
    session_dir = ST_DIR / session_id
    if not session_dir.exists():
        return f"Session '{session_id}' not found. Use session_create() first."
    ts = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    entry = f'## {agent_id} @ {ts}\n\n{content}\n\n---\n\n'
    with open(session_dir / 'context.md', 'a') as f:
        f.write(entry)
    meta_path = session_dir / 'meta.json'
    meta = json.loads(meta_path.read_text())
    meta['entries'].append({'agent': agent_id, 'timestamp': ts})
    meta['last_updated'] = datetime.now(tz=timezone.utc).isoformat()
    meta_path.write_text(json.dumps(meta, indent=2))
    return f'Written to session {session_id} ({len(content)} chars)'


@mcp.tool()
def session_read(session_id: str) -> str:
    """
    Read the full context of an active session buffer.
    """
    session_dir = ST_DIR / session_id
    if not session_dir.exists():
        return f"Session '{session_id}' not found."
    return (session_dir / 'context.md').read_text()


@mcp.tool()
def session_list() -> str:
    """
    List all active short-term session buffers.
    """
    if not ST_DIR.exists() or not any(ST_DIR.iterdir()):
        return 'No active sessions.'
    rows = []
    for session_dir in sorted(ST_DIR.iterdir()):
        meta_path = session_dir / 'meta.json'
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            rows.append(
                f"{meta['session_id']} | {meta['name']} | "
                f"entries:{len(meta.get('entries',[]))} | created:{meta['created'][:16]}"
            )
    return '\n'.join(rows)


if __name__ == '__main__':
    mcp.run(transport='stdio')
