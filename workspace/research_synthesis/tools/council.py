#!/usr/bin/env python3
"""
council.py — Research Council facilitated round-table.

Convenes all 5 research agents in a two-round executive meeting to
deliberate on a proposed PDF topic, then synthesizes a partial content.json
brief (executive_summary, key_takeaways, section_outline).

Usage:
    python3 council.py "AI agents in healthcare: adoption barriers"
    python3 council.py "..." --dry-run
    python3 council.py --list-agents
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_OS_ROOT = Path(os.environ.get('OS_ROOT', os.environ.get('HERMES_HOME', '/opt/data') + '/agentic-os-root'))
_RESEARCH_ROOT = _OS_ROOT / 'workspace' / 'research_synthesis'
MANIFEST_PATH = _OS_ROOT / 'system' / 'manifest.json'
CONTENT_STRATEGY_PATH = _RESEARCH_ROOT / 'content_strategy.md'
OUTPUT_ROOT = _RESEARCH_ROOT / 'product'

# Routed through the Hermes CLI (-z one-shot query), same as every other
# agent script in this OS (code_audit.sh, daily_brief.sh, run_deployment_guide_review.sh,
# etc.) — Hermes itself fans out through the loopback OmniRoute proxy per
# system/scripts/hermes_route.sh. No direct/paid API client here.
HERMES_BIN = os.environ.get('HERMES_BIN', '/opt/hermes/.venv/bin/hermes')
HERMES_TIMEOUT_S = 300

MODEL_ASSIGNMENTS = {
    'sales.cmo':             'os-standard',
    'finance.cfo':           'os-standard',
    'engineering.editor':    'os-standard',
    'sales.social':          'os-standard',
    'engineering.automation': 'os-standard',
}
SYNTHESIS_MODEL = 'os-precision'

# 2026-08-16 org prune cut research.victoria/marcus/sophia/dana as duplicate
# registered agents — their capabilities were already covered by the agents
# below. One seat per capability, not two: victoria -> sales.cmo (product
# positioning, CMO territory — marcus already covers the financial angle),
# marcus -> finance.cfo (direct), sophia -> sales.social (same territory
# Alex already owned, this is why sophia was cut as her duplicate),
# dana -> engineering.automation (direct — this is why dana was cut as
# Ruby Tran's duplicate).
COUNCIL_ORDER = [
    'sales.cmo',
    'finance.cfo',
    'sales.social',
    'engineering.editor',
    'engineering.automation',
]

# finance.cfo/sales.cmo/engineering.automation carry no `role` field in
# manifest.json (org-chart display uses `persona` only) — sales.social and
# engineering.editor already have one and use it via the fallback below.
ROLE_LABELS = {
    'finance.cfo': 'Chief Financial Officer',
    'sales.cmo': 'Chief Marketing Officer',
    'engineering.automation': 'Automation Engineer',
}


@dataclass
class CouncilAgent:
    id: str
    name: str
    role: str
    model: str
    soul_path: Path
    soul_text: str


@dataclass
class AgentTurn:
    agent_id: str
    agent_name: str
    round: int
    content: str = ''
    error: Optional[str] = None


def load_agents() -> list[CouncilAgent]:
    """Load the 5 research council agents from manifest.json."""
    manifest = json.loads(MANIFEST_PATH.read_text())
    all_agents = manifest.get('agents', {})
    agents = []
    for agent_id in COUNCIL_ORDER:
        cfg = all_agents.get(agent_id)
        if not cfg:
            raise KeyError(f"Agent {agent_id!r} not found in manifest")
        soul_path = Path(cfg['soul'])
        if not soul_path.exists():
            raise FileNotFoundError(f"SOUL.md missing for {agent_id}: {soul_path}")
        agents.append(CouncilAgent(
            id=agent_id,
            name=cfg['name'],
            role=ROLE_LABELS.get(agent_id) or cfg.get('role') or cfg['name'],
            model=MODEL_ASSIGNMENTS[agent_id],
            soul_path=soul_path,
            soul_text=soul_path.read_text(encoding='utf-8'),
        ))
    return agents


def build_round1_messages(agent: CouncilAgent, topic: str) -> tuple[str, list[dict]]:
    system = (
        f"{agent.soul_text}\n\n"
        f"You are {agent.name}, {agent.role}. "
        "You are attending a research council meeting to evaluate a proposed topic "
        "for the AI + Society Series PDF product line. "
        "Raise 1–2 specific questions about this topic from your domain perspective. "
        "Be direct. No preamble. Return only your questions, one per line."
    )
    messages = [{'role': 'user', 'content': f"Proposed topic: {topic}"}]
    return system, messages


def _call_hermes(model: str, system: str, user: str, retry: int = 1) -> str:
    """Single Hermes CLI call (-z one-shot query) with one retry on failure/timeout."""
    prompt = f"{system}\n\n{user}"
    last_exc: Optional[Exception] = None
    for attempt in range(retry + 1):
        try:
            result = subprocess.run(
                [HERMES_BIN, '-m', model, '-z', prompt],
                capture_output=True, text=True, timeout=HERMES_TIMEOUT_S, check=True,
            )
            output = result.stdout.strip()
            if not output:
                raise RuntimeError(f"empty response from hermes (stderr: {result.stderr.strip()})")
            return output
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError) as exc:
            last_exc = exc
            if attempt < retry:
                time.sleep(5)
                continue
            raise last_exc


def _call_api(agent: CouncilAgent, system: str,
              messages: list[dict], retry: int = 1, max_tokens: int = 512) -> str:
    """Single agent turn via Hermes. max_tokens kept for call-site compatibility (unused: Hermes CLI has no per-call token cap)."""
    user = messages[-1]['content']
    return _call_hermes(agent.model, system, user, retry=retry)


def run_round1(agents: list[CouncilAgent], topic: str,
               dry_run: bool = False) -> list[AgentTurn]:
    """Round 1: each agent raises 1-2 domain questions."""
    turns = []
    for agent in agents:
        if dry_run:
            system, messages = build_round1_messages(agent, topic)
            print(f"\n[DRY RUN] {agent.name} — Round 1 system prompt:\n{system[:300]}...")
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=1, content='[DRY RUN]'))
            continue
        print(f"  [{agent.name}] asking questions...", end='', flush=True)
        system, messages = build_round1_messages(agent, topic)
        try:
            content = _call_api(agent, system, messages, max_tokens=512)
            print(' done')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=1, content=content))
        except Exception as exc:
            print(f' ERROR: {exc}')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=1, error=str(exc)))
    return turns


def build_questions_block(round1_turns: list[AgentTurn]) -> str:
    """Format Round 1 questions into a shared context block."""
    parts = []
    for turn in round1_turns:
        if not turn.error and turn.content and turn.content != '[DRY RUN]':
            parts.append(f"**{turn.agent_name}:**\n{turn.content}")
    return "\n\n".join(parts)


def build_round2_messages(agent: CouncilAgent, topic: str,
                          questions_block: str) -> tuple[str, list[dict]]:
    extra = ''
    if agent.id == 'sales.cmo':
        extra = (' Open with a single sentence that frames the meeting for the council'
                 ' before delivering your brief.')
    elif agent.id == 'engineering.editor':
        extra = (' After your brief, append on a new line: '
                 '"Quality verdict: PASS | CONDITIONAL | HOLD — [one-sentence reason]"')

    system = (
        f"{agent.soul_text}\n\n"
        f"You are {agent.name}, {agent.role}. "
        "The council has raised questions about a proposed PDF topic "
        "for the AI + Society Series. "
        "Deliver your domain brief in 150–250 words. "
        "Lead with your strongest point. "
        "Address the questions raised where relevant. "
        f"No preamble.{extra}"
    )
    user = (
        f"Proposed topic: {topic}\n\n"
        f"Questions raised in Round 1:\n\n{questions_block}"
    )
    messages = [{'role': 'user', 'content': user}]
    return system, messages


def run_round2(agents: list[CouncilAgent], topic: str,
               round1_turns: list[AgentTurn],
               dry_run: bool = False) -> list[AgentTurn]:
    """Round 2: each agent delivers their domain brief."""
    questions_block = build_questions_block(round1_turns)
    turns = []
    for agent in agents:
        if dry_run:
            system, messages = build_round2_messages(agent, topic, questions_block)
            print(f"\n[DRY RUN] {agent.name} — Round 2 system prompt:\n{system[:300]}...")
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=2, content='[DRY RUN]'))
            continue
        print(f"  [{agent.name}] writing brief...", end='', flush=True)
        system, messages = build_round2_messages(agent, topic, questions_block)
        try:
            content = _call_api(agent, system, messages, retry=1, max_tokens=1536)
            print(' done')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=2, content=content))
        except Exception as exc:
            print(f' ERROR: {exc}')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=2, error=str(exc)))
    return turns


def render_transcript(round1_turns: list[AgentTurn],
                      round2_turns: list[AgentTurn]) -> str:
    """Render all agent turns as an attributed markdown transcript."""
    lines = ['# Council Transcript\n', '## Round 1 — Questions\n']
    for turn in round1_turns:
        if turn.error:
            lines.append(f"### {turn.agent_name}\n**ERROR:** {turn.error}\n")
        else:
            lines.append(f"### {turn.agent_name}\n{turn.content}\n")
    lines.append('\n## Round 2 — Briefs\n')
    for turn in round2_turns:
        if turn.error:
            lines.append(f"### {turn.agent_name}\n**ERROR:** {turn.error}\n")
        else:
            lines.append(f"### {turn.agent_name}\n{turn.content}\n")
    return '\n'.join(lines)


_SYNTHESIS_SCHEMA = {'executive_summary', 'key_takeaways', 'section_outline'}

_SYNTHESIS_SYSTEM = (
    "You are synthesizing an executive research council meeting into a structured brief "
    "for the AI + Society Series PDF product line. "
    "Follow the voice and commercial framing rules in the attached content strategy exactly. "
    "Return ONLY a JSON object with these exact keys:\n"
    '  "executive_summary": string (250-350 words, HTML <p> tags, first-person voice),\n'
    '  "key_takeaways": array of 5-8 strings (buyer-facing, specific, no hedging),\n'
    '  "section_outline": array of {"title": string, "scope": string} objects '
    "(one scope sentence each — what that section will argue, not just describe).\n"
    "No markdown wrapping, no preamble. Raw JSON only."
)


def synthesize(transcript: str, dry_run: bool = False,
               output_dir: Optional[Path] = None) -> Optional[dict]:
    """Synthesize the full transcript into a partial content.json."""
    if dry_run:
        print(f"\n[DRY RUN] Synthesis — would call {SYNTHESIS_MODEL} with full transcript")
        return None

    strategy = CONTENT_STRATEGY_PATH.read_text(encoding='utf-8')
    system = f"{_SYNTHESIS_SYSTEM}\n\nContent strategy (voice authority):\n\n{strategy}"

    print(f"  [Synthesis] calling {SYNTHESIS_MODEL}...", end='', flush=True)
    try:
        raw = _call_hermes(SYNTHESIS_MODEL, system, transcript, retry=1)
        print(' done')
    except Exception as exc:
        print(f' ERROR: {exc}')
        return None

    # Strip markdown code fences if model wraps the JSON
    raw = re.sub(r'```(?:json)?\s*', '', raw).strip()

    try:
        result = json.loads(raw)
        missing = _SYNTHESIS_SCHEMA - set(result.keys())
        if missing:
            raise ValueError(f"Missing keys: {missing}")
        for entry in result.get('section_outline', []):
            if not isinstance(entry, dict) or 'title' not in entry or 'scope' not in entry:
                raise ValueError(f"section_outline entry missing title/scope: {entry!r}")
        return result
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"  [Synthesis] malformed response ({exc}) — saving raw")
        save_dir = output_dir or OUTPUT_ROOT
        (save_dir / 'brief_raw.txt').write_text(raw, encoding='utf-8')
        return None


def _topic_slug(topic: str) -> str:
    slug = re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
    return slug[:60]


def write_output(slug: str, round1_turns: list[AgentTurn],
                 round2_turns: list[AgentTurn],
                 brief: Optional[dict],
                 metadata: dict,
                 out_dir: Optional[Path] = None) -> Path:
    """Write transcript.md, brief.json, and metadata.json to a dated output dir."""
    if out_dir is None:
        date_str = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')
        out_dir = OUTPUT_ROOT / f"council_{date_str}_{slug}"
    out_dir.mkdir(parents=True, exist_ok=True)

    transcript = render_transcript(round1_turns, round2_turns)
    (out_dir / 'transcript.md').write_text(transcript, encoding='utf-8')

    if brief is not None:
        (out_dir / 'brief.json').write_text(
            json.dumps(brief, indent=2, ensure_ascii=False), encoding='utf-8'
        )

    (out_dir / 'metadata.json').write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8'
    )

    return out_dir


def print_agent_roster() -> None:
    agents = load_agents()
    print("\nResearch Council Roster\n" + "─" * 40)
    for agent in agents:
        print(f"  {agent.name:<22} {agent.role:<30} [{agent.model}]")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Research Council — facilitated two-round executive meeting'
    )
    parser.add_argument('topic', nargs='?', help='Topic seed for the council session')
    parser.add_argument('--dry-run', action='store_true',
                        help='Print all prompts without calling the API')
    parser.add_argument('--list-agents', action='store_true',
                        help='Show council roster and model assignments')
    args = parser.parse_args()

    if args.list_agents:
        print_agent_roster()
        return

    if not args.topic:
        parser.error("Provide a topic seed, e.g.: council.py \"AI in healthcare\"")

    topic = args.topic
    slug = _topic_slug(topic)

    print(f"\nResearch Council — {datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')}")
    print(f"Topic: {topic}\n")

    agents = load_agents()

    print("── Round 1: Questions ──────────────────────────────")
    round1_turns = run_round1(agents, topic, dry_run=args.dry_run)

    print("\n── Round 2: Briefs ─────────────────────────────────")
    round2_turns = run_round2(agents, topic, round1_turns, dry_run=args.dry_run)

    print("\n── Synthesis ───────────────────────────────────────")
    transcript = render_transcript(round1_turns, round2_turns)

    # Create output dir before synthesis so brief_raw.txt has a home
    date_str = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')
    out_dir = OUTPUT_ROOT / f"council_{date_str}_{slug}"
    out_dir.mkdir(parents=True, exist_ok=True)

    brief = synthesize(transcript, dry_run=args.dry_run, output_dir=out_dir)

    metadata = {
        'topic': topic,
        'date': date_str,
        'models': {a.id: a.model for a in agents},
        'james_verdict': None,
        'timestamp': datetime.now(tz=timezone.utc).isoformat(),
    }

    # Extract James's quality verdict from his Round 2 turn
    for turn in round2_turns:
        if turn.agent_id == 'engineering.editor' and not turn.error:
            match = re.search(r'Quality verdict:\s*(PASS|CONDITIONAL|HOLD)[^\n]*', turn.content)
            if match:
                metadata['james_verdict'] = match.group(0)
            break

    out_dir = write_output(slug, round1_turns, round2_turns, brief, metadata, out_dir=out_dir)

    print(f"\n── Output ──────────────────────────────────────────")
    print(f"  {out_dir}/")
    print(f"  ├─ transcript.md")
    if brief is not None:
        print(f"  ├─ brief.json")
    print(f"  └─ metadata.json")
    if metadata['james_verdict']:
        print(f"\n  James verdict: {metadata['james_verdict']}")
    if not brief and not args.dry_run:
        print("\n  ⚠  Synthesis failed — check brief_raw.txt")


if __name__ == '__main__':
    main()
