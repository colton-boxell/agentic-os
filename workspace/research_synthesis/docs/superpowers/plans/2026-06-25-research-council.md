# Research Council Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `tools/council.py` — a facilitated two-round executive council where 6 research agents deliberate on a proposed PDF topic and produce a partial `content.json` brief.

**Architecture:** Sequential API calls across two rounds (questions, then briefs) with a final Opus synthesis pass. All 6 agents are loaded dynamically from `system/manifest.json`. Outputs three files into a dated `product/council_*/` directory.

**Tech Stack:** Python 3.11+, `anthropic` SDK, `pytest` + `unittest.mock` for tests.

## Global Constraints

- Model IDs are exact: `claude-opus-4-8` (Victoria, Marcus, James), `claude-sonnet-4-6` (Sophia, Alex, Dana)
- `thinking: {"type": "adaptive"}` on all API calls
- Council meeting order: Victoria → Marcus → Sophia → Alex → James → Dana
- Brief word target per agent: 150–250 words
- Synthesis output keys (exact): `executive_summary`, `key_takeaways`, `section_outline`
- `section_outline` entries are `{"title": str, "scope": str}` objects
- Output path: `/opt/data/agentic-os-root/workspace/research_synthesis/product/council_YYYY-MM-DD_<slug>/`
- No new dependencies — `anthropic` is already installed

---

## File Structure

| File | Action | Responsibility |
|---|---|---|
| `tools/council.py` | Create | All council logic — data structures, round runners, synthesis, output writer, CLI |
| `tests/test_council.py` | Create | Full test suite with mocked anthropic client |

---

### Task 1: Data structures + agent loader

**Files:**
- Create: `tools/council.py` (scaffold + data layer only)
- Create: `tests/test_council.py`

**Interfaces:**
- Produces: `CouncilAgent` dataclass, `AgentTurn` dataclass, `load_agents() -> list[CouncilAgent]`

- [ ] **Step 1: Create the test file**

```python
# tests/test_council.py
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

import pytest

# Add tools/ to path so we can import council directly
sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))

import council


FAKE_MANIFEST = {
    "agents": {
        "research.victoria": {
            "name": "Victoria Chen",
            "role": "Business Strategist",
            "soul": "/fake/strategy/SOUL.md",
            "project": "research_synthesis",
        },
        "research.marcus": {
            "name": "Marcus Reid",
            "role": "Financial Advisor",
            "soul": "/fake/finance/SOUL.md",
            "project": "research_synthesis",
        },
        "research.sophia": {
            "name": "Sophia Alvarez",
            "role": "Marketing & Distribution",
            "soul": "/fake/marketing/SOUL.md",
            "project": "research_synthesis",
        },
        "sales.social": {
            "name": "Alex Reyes",
            "role": "Social Media Strategist",
            "soul": "/fake/social/SOUL.md",
            "project": "research_synthesis",
        },
        "engineering.editor": {
            "name": "James Okafor",
            "role": "Product & Content Advisor",
            "soul": "/fake/product/SOUL.md",
            "project": "research_synthesis",
        },
        "research.dana": {
            "name": "Dana Kowalski",
            "role": "Operations & Automation",
            "soul": "/fake/operations/SOUL.md",
            "project": "research_synthesis",
        },
        "career.jordan": {
            "name": "Jordan",
            "role": "Career Advisor",
            "soul": "/fake/career/SOUL.md",
            "project": "career",
        },
    }
}


def fake_soul(agent_id: str) -> str:
    return f"I am the soul of {agent_id}."


def test_load_agents_returns_six_research_agents():
    soul_content = fake_soul("research.victoria")
    with patch("council.MANIFEST_PATH") as mock_path, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert len(agents) == 6
    ids = [a.id for a in agents]
    assert "research.victoria" in ids
    assert "career.jordan" not in ids


def test_load_agents_order():
    soul_content = fake_soul("research.victoria")
    with patch("council.MANIFEST_PATH") as mock_path, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert [a.id for a in agents] == council.COUNCIL_ORDER


def test_load_agents_model_assignments():
    with patch("council.MANIFEST_PATH") as mock_path, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        agents = council.load_agents()

    by_id = {a.id: a for a in agents}
    assert by_id["research.victoria"].model == "claude-opus-4-8"
    assert by_id["research.marcus"].model == "claude-opus-4-8"
    assert by_id["engineering.editor"].model == "claude-opus-4-8"
    assert by_id["research.sophia"].model == "claude-sonnet-4-6"
    assert by_id["sales.social"].model == "claude-sonnet-4-6"
    assert by_id["research.dana"].model == "claude-sonnet-4-6"


def test_load_agents_missing_soul_raises():
    with patch("council.MANIFEST_PATH") as mock_path, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="research.victoria"):
            council.load_agents()
```

- [ ] **Step 2: Run test to confirm it fails (module doesn't exist yet)**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v 2>&1 | head -20
```

Expected: `ModuleNotFoundError: No module named 'council'`

- [ ] **Step 3: Create `tools/council.py` with data structures and loader**

```python
#!/usr/bin/env python3
"""
council.py — Research Council facilitated round-table.

Convenes all 6 research agents in a two-round executive meeting to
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
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import anthropic

_OS_ROOT = Path(os.environ.get('OS_ROOT', os.environ.get('HERMES_HOME', '/opt/data') + '/agentic-os-root'))
_RESEARCH_ROOT = Path('/opt/data/agentic-os-root/workspace/research_synthesis')
MANIFEST_PATH = _OS_ROOT / 'system' / 'manifest.json'
CONTENT_STRATEGY_PATH = _RESEARCH_ROOT / 'content_strategy.md'
OUTPUT_ROOT = _RESEARCH_ROOT / 'product'

MODEL_ASSIGNMENTS = {
    'research.victoria': 'claude-opus-4-8',
    'research.marcus':   'claude-opus-4-8',
    'engineering.editor':    'claude-opus-4-8',
    'research.sophia':   'claude-sonnet-4-6',
    'sales.social':     'claude-sonnet-4-6',
    'research.dana':     'claude-sonnet-4-6',
}

COUNCIL_ORDER = [
    'research.victoria',
    'research.marcus',
    'research.sophia',
    'sales.social',
    'engineering.editor',
    'research.dana',
]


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
    """Load the 6 research council agents from manifest.json."""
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
            role=cfg['role'],
            model=MODEL_ASSIGNMENTS[agent_id],
            soul_path=soul_path,
            soul_text=soul_path.read_text(encoding='utf-8'),
        ))
    return agents


if __name__ == '__main__':
    pass  # CLI added in Task 5
```

- [ ] **Step 4: Run tests**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v
```

Expected: 4 tests pass.

- [ ] **Step 5: Commit**

```bash
git add tools/council.py tests/test_council.py
git commit -m "feat: council data structures and agent loader"
```

---

### Task 2: Round 1 — Questions

**Files:**
- Modify: `tools/council.py` — add `build_round1_messages()`, `run_round1()`
- Modify: `tests/test_council.py` — add Round 1 tests

**Interfaces:**
- Consumes: `CouncilAgent`, `AgentTurn` from Task 1
- Produces:
  - `build_round1_messages(agent: CouncilAgent, topic: str) -> tuple[str, list[dict]]` — returns `(system_prompt, messages)`
  - `run_round1(client, agents: list[CouncilAgent], topic: str, dry_run: bool = False) -> list[AgentTurn]`

- [ ] **Step 1: Add Round 1 tests**

Append to `tests/test_council.py`:

```python
# ── Round 1 ──────────────────────────────────────────────────────────────────

def make_agent(agent_id: str, model: str = "claude-opus-4-8") -> council.CouncilAgent:
    name_map = {
        "research.victoria": ("Victoria Chen", "Business Strategist"),
        "research.marcus":   ("Marcus Reid", "Financial Advisor"),
        "research.sophia":   ("Sophia Alvarez", "Marketing & Distribution"),
        "sales.social":     ("Alex Reyes", "Social Media Strategist"),
        "engineering.editor":    ("James Okafor", "Product & Content Advisor"),
        "research.dana":     ("Dana Kowalski", "Operations & Automation"),
    }
    name, role = name_map[agent_id]
    return council.CouncilAgent(
        id=agent_id, name=name, role=role, model=model,
        soul_path=Path(f"/fake/{agent_id}/SOUL.md"),
        soul_text=f"Soul of {name}.",
    )


def test_round1_system_prompt_contains_soul():
    agent = make_agent("research.victoria")
    system, _ = council.build_round1_messages(agent, "test topic")
    assert "Soul of Victoria Chen" in system


def test_round1_system_prompt_contains_name_and_role():
    agent = make_agent("research.victoria")
    system, _ = council.build_round1_messages(agent, "test topic")
    assert "Victoria Chen" in system
    assert "Business Strategist" in system


def test_round1_user_message_contains_topic():
    agent = make_agent("research.marcus")
    _, messages = council.build_round1_messages(agent, "AI in supply chains")
    assert any("AI in supply chains" in m["content"] for m in messages)


def _mock_response(text: str):
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.content = [block]
    return response


def test_run_round1_returns_one_turn_per_agent():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("Question 1?\nQuestion 2?")

    turns = council.run_round1(mock_client, agents, "test topic")

    assert len(turns) == 6
    assert mock_client.messages.create.call_count == 6


def test_run_round1_records_error_on_api_failure():
    agents = [make_agent("research.victoria")]
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = anthropic.APIStatusError(
        "overloaded", response=MagicMock(status_code=529), body={}
    )

    turns = council.run_round1(mock_client, agents, "test topic")

    assert len(turns) == 1
    assert turns[0].error is not None
    assert turns[0].content == ''


def test_run_round1_dry_run_skips_api():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    mock_client = MagicMock()

    turns = council.run_round1(mock_client, agents, "test topic", dry_run=True)

    mock_client.messages.create.assert_not_called()
    assert len(turns) == 6
    assert all(t.content == '[DRY RUN]' for t in turns)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v -k "round1"
```

Expected: `AttributeError: module 'council' has no attribute 'build_round1_messages'`

- [ ] **Step 3: Add Round 1 implementation to `tools/council.py`**

Add after `load_agents()`:

```python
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


def _call_api(client, agent: CouncilAgent, system: str,
              messages: list[dict], retry: int = 1) -> str:
    """Single API call with one retry on timeout/overload."""
    for attempt in range(retry + 1):
        try:
            response = client.messages.create(
                model=agent.model,
                max_tokens=512,
                thinking={'type': 'adaptive'},
                system=system,
                messages=messages,
            )
            for block in response.content:
                if block.type == 'text':
                    return block.text.strip()
            return ''
        except (anthropic.APITimeoutError, anthropic.APIStatusError) as exc:
            if attempt < retry:
                time.sleep(5)
                continue
            raise


def run_round1(client, agents: list[CouncilAgent], topic: str,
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
            content = _call_api(client, agent, system, messages)
            print(' done')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=1, content=content))
        except Exception as exc:
            print(f' ERROR: {exc}')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=1, error=str(exc)))
    return turns
```

- [ ] **Step 4: Run tests**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v
```

Expected: all tests pass (10 total).

- [ ] **Step 5: Commit**

```bash
git add tools/council.py tests/test_council.py
git commit -m "feat: round 1 question prompts and runner"
```

---

### Task 3: Round 2 — Briefs

**Files:**
- Modify: `tools/council.py` — add `build_questions_block()`, `build_round2_messages()`, `run_round2()`
- Modify: `tests/test_council.py` — add Round 2 tests

**Interfaces:**
- Consumes: `AgentTurn` list from `run_round1()`; `CouncilAgent` list; `_call_api()` from Task 2
- Produces:
  - `build_questions_block(round1_turns: list[AgentTurn]) -> str`
  - `build_round2_messages(agent: CouncilAgent, topic: str, questions_block: str) -> tuple[str, list[dict]]`
  - `run_round2(client, agents: list[CouncilAgent], topic: str, round1_turns: list[AgentTurn], dry_run: bool = False) -> list[AgentTurn]`

- [ ] **Step 1: Add Round 2 tests**

Append to `tests/test_council.py`:

```python
# ── Round 2 ──────────────────────────────────────────────────────────────────

def test_build_questions_block_excludes_errors():
    turns = [
        council.AgentTurn("research.victoria", "Victoria Chen", 1, content="Is there a clear buyer?"),
        council.AgentTurn("research.marcus", "Marcus Reid", 1, error="timeout"),
        council.AgentTurn("research.sophia", "Sophia Alvarez", 1, content="What's the distribution channel?"),
    ]
    block = council.build_questions_block(turns)
    assert "Victoria Chen" in block
    assert "Is there a clear buyer?" in block
    assert "Marcus Reid" not in block
    assert "Sophia Alvarez" in block


def test_round2_system_prompt_contains_soul():
    agent = make_agent("engineering.editor")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Soul of James Okafor" in system


def test_round2_victoria_gets_framing_instruction():
    agent = make_agent("research.victoria")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "framing sentence" in system.lower() or "open" in system.lower()


def test_round2_james_gets_verdict_instruction():
    agent = make_agent("engineering.editor")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" in system
    assert "PASS" in system


def test_round2_non_special_agents_lack_extra_instructions():
    agent = make_agent("research.marcus")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" not in system
    assert "framing sentence" not in system.lower()


def test_round2_user_message_contains_topic_and_questions():
    agent = make_agent("research.dana")
    _, messages = council.build_round2_messages(agent, "AI in logistics", "Some questions here")
    user_text = " ".join(m["content"] for m in messages if m["role"] == "user")
    assert "AI in logistics" in user_text
    assert "Some questions here" in user_text


def test_run_round2_returns_one_turn_per_agent():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    r1_turns = [
        council.AgentTurn(aid, aid, 1, content="A question?")
        for aid in council.COUNCIL_ORDER
    ]
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("My brief.")

    turns = council.run_round2(mock_client, agents, "test topic", r1_turns)

    assert len(turns) == 6
    assert all(t.round == 2 for t in turns)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v -k "round2 or questions_block"
```

Expected: `AttributeError: module 'council' has no attribute 'build_questions_block'`

- [ ] **Step 3: Add Round 2 implementation to `tools/council.py`**

Add after `run_round1()`:

```python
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
    if agent.id == 'research.victoria':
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


def run_round2(client, agents: list[CouncilAgent], topic: str,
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
            content = _call_api(client, agent, system, messages, retry=1)
            print(' done')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=2, content=content))
        except Exception as exc:
            print(f' ERROR: {exc}')
            turns.append(AgentTurn(agent_id=agent.id, agent_name=agent.name,
                                   round=2, error=str(exc)))
    return turns
```

- [ ] **Step 4: Run tests**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v
```

Expected: all tests pass (18 total).

- [ ] **Step 5: Commit**

```bash
git add tools/council.py tests/test_council.py
git commit -m "feat: round 2 brief prompts and runner"
```

---

### Task 4: Synthesis

**Files:**
- Modify: `tools/council.py` — add `render_transcript()`, `synthesize()`
- Modify: `tests/test_council.py` — add synthesis tests

**Interfaces:**
- Consumes: `list[AgentTurn]` from Tasks 2 and 3; `CONTENT_STRATEGY_PATH`
- Produces:
  - `render_transcript(round1_turns: list[AgentTurn], round2_turns: list[AgentTurn]) -> str`
  - `synthesize(client, transcript: str, dry_run: bool = False) -> Optional[dict]`
  - Returns dict with keys `executive_summary` (str), `key_takeaways` (list[str]), `section_outline` (list[dict])

- [ ] **Step 1: Add synthesis tests**

Append to `tests/test_council.py`:

```python
# ── Synthesis ─────────────────────────────────────────────────────────────────

def make_turns(round_num: int) -> list[council.AgentTurn]:
    return [
        council.AgentTurn(aid, aid.split(".")[-1].title(), round_num, content=f"Content from {aid}")
        for aid in council.COUNCIL_ORDER
    ]


def test_render_transcript_contains_all_agents():
    r1 = make_turns(1)
    r2 = make_turns(2)
    transcript = council.render_transcript(r1, r2)
    for aid in council.COUNCIL_ORDER:
        short = aid.split(".")[-1].title()
        assert short in transcript


def test_render_transcript_marks_errors():
    r1 = [council.AgentTurn("research.victoria", "Victoria Chen", 1, error="timeout")]
    r2 = []
    transcript = council.render_transcript(r1, r2)
    assert "ERROR" in transcript or "error" in transcript


def test_synthesize_returns_required_keys():
    valid_response = json.dumps({
        "executive_summary": "<p>Summary here.</p>",
        "key_takeaways": ["Takeaway one.", "Takeaway two."],
        "section_outline": [{"title": "Section 1", "scope": "Covers X."}],
    })
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response(valid_response)

    with patch("pathlib.Path.read_text", return_value="content strategy text"):
        result = council.synthesize(mock_client, "transcript text")

    assert "executive_summary" in result
    assert "key_takeaways" in result
    assert "section_outline" in result
    assert isinstance(result["key_takeaways"], list)
    assert isinstance(result["section_outline"], list)


def test_synthesize_returns_none_and_saves_raw_on_bad_json(tmp_path):
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("not json at all")

    with patch("pathlib.Path.read_text", return_value="strategy"), \
         patch("council.OUTPUT_ROOT", tmp_path):
        result = council.synthesize(mock_client, "transcript", output_dir=tmp_path)

    assert result is None
    raw_files = list(tmp_path.glob("brief_raw.txt"))
    assert len(raw_files) == 1


def test_synthesize_dry_run_skips_api():
    mock_client = MagicMock()
    with patch("pathlib.Path.read_text", return_value="strategy"):
        result = council.synthesize(mock_client, "transcript", dry_run=True)
    mock_client.messages.create.assert_not_called()
    assert result is None
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v -k "transcript or synthesize"
```

Expected: `AttributeError: module 'council' has no attribute 'render_transcript'`

- [ ] **Step 3: Add synthesis implementation to `tools/council.py`**

Add after `run_round2()`:

```python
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


def synthesize(client, transcript: str, dry_run: bool = False,
               output_dir: Optional[Path] = None) -> Optional[dict]:
    """Synthesize the full transcript into a partial content.json."""
    if dry_run:
        print("\n[DRY RUN] Synthesis — would call Opus 4.8 with full transcript")
        return None

    strategy = CONTENT_STRATEGY_PATH.read_text(encoding='utf-8')
    system = f"{_SYNTHESIS_SYSTEM}\n\nContent strategy (voice authority):\n\n{strategy}"

    print("  [Synthesis] calling Opus 4.8...", end='', flush=True)
    try:
        response = client.messages.create(
            model='claude-opus-4-8',
            max_tokens=2048,
            thinking={'type': 'adaptive'},
            system=system,
            messages=[{'role': 'user', 'content': transcript}],
        )
        raw = ''
        for block in response.content:
            if block.type == 'text':
                raw = block.text.strip()
                break
        print(' done')
    except Exception as exc:
        print(f' ERROR: {exc}')
        return None

    # Strip markdown code fences if model wraps the JSON
    raw = re.sub(r'^```(?:json)?\n?', '', raw).rstrip('`').strip()

    try:
        result = json.loads(raw)
        missing = _SYNTHESIS_SCHEMA - set(result.keys())
        if missing:
            raise ValueError(f"Missing keys: {missing}")
        return result
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"  [Synthesis] malformed response ({exc}) — saving raw")
        save_dir = output_dir or OUTPUT_ROOT
        (save_dir / 'brief_raw.txt').write_text(raw, encoding='utf-8')
        return None
```

- [ ] **Step 4: Run tests**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v
```

Expected: all tests pass (23 total).

- [ ] **Step 5: Commit**

```bash
git add tools/council.py tests/test_council.py
git commit -m "feat: transcript renderer and synthesis step"
```

---

### Task 5: Output writer + CLI

**Files:**
- Modify: `tools/council.py` — add `write_output()`, `main()`
- Modify: `tests/test_council.py` — add output and CLI tests

**Interfaces:**
- Consumes: all prior functions
- Produces: `write_output()`, `main()`, fully working CLI

- [ ] **Step 1: Add output + CLI tests**

Append to `tests/test_council.py`:

```python
# ── Output writer ─────────────────────────────────────────────────────────────

def test_write_output_creates_three_files(tmp_path):
    r1 = make_turns(1)
    r2 = make_turns(2)
    brief = {
        "executive_summary": "<p>Summary.</p>",
        "key_takeaways": ["Takeaway one."],
        "section_outline": [{"title": "S1", "scope": "Covers X."}],
    }
    metadata = {"topic": "test", "models": {}, "timestamp": "2026-06-25T00:00:00Z"}

    with patch("council.OUTPUT_ROOT", tmp_path):
        out_dir = council.write_output("test-slug", r1, r2, brief, metadata)

    assert (out_dir / "transcript.md").exists()
    assert (out_dir / "brief.json").exists()
    assert (out_dir / "metadata.json").exists()


def test_write_output_brief_json_is_valid(tmp_path):
    r1 = make_turns(1)
    r2 = make_turns(2)
    brief = {
        "executive_summary": "<p>Summary.</p>",
        "key_takeaways": ["Takeaway."],
        "section_outline": [{"title": "S1", "scope": "Covers X."}],
    }
    metadata = {"topic": "test", "models": {}, "timestamp": "2026-06-25T00:00:00Z"}

    with patch("council.OUTPUT_ROOT", tmp_path):
        out_dir = council.write_output("test-slug", r1, r2, brief, metadata)

    loaded = json.loads((out_dir / "brief.json").read_text())
    assert loaded["executive_summary"] == "<p>Summary.</p>"


def test_write_output_skips_brief_when_none(tmp_path):
    r1 = make_turns(1)
    r2 = make_turns(2)
    metadata = {"topic": "test", "models": {}, "timestamp": "2026-06-25T00:00:00Z"}

    with patch("council.OUTPUT_ROOT", tmp_path):
        out_dir = council.write_output("test-slug", r1, r2, None, metadata)

    assert (out_dir / "transcript.md").exists()
    assert not (out_dir / "brief.json").exists()


# ── CLI ───────────────────────────────────────────────────────────────────────

def test_list_agents_prints_all_six(capsys):
    with patch("council.MANIFEST_PATH") as _mp, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        council.print_agent_roster()

    out = capsys.readouterr().out
    for name in ["Victoria Chen", "Marcus Reid", "Sophia Alvarez",
                 "Alex Reyes", "James Okafor", "Dana Kowalski"]:
        assert name in out
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v -k "write_output or list_agents"
```

Expected: `AttributeError: module 'council' has no attribute 'write_output'`

- [ ] **Step 3: Add output writer and CLI to `tools/council.py`**

Add after `synthesize()`:

```python
def _topic_slug(topic: str) -> str:
    slug = re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
    return slug[:60]


def write_output(slug: str, round1_turns: list[AgentTurn],
                 round2_turns: list[AgentTurn],
                 brief: Optional[dict],
                 metadata: dict) -> Path:
    """Write transcript.md, brief.json, and metadata.json to a dated output dir."""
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
    client = None if args.dry_run else anthropic.Anthropic()

    print("── Round 1: Questions ──────────────────────────────")
    round1_turns = run_round1(client, agents, topic, dry_run=args.dry_run)

    print("\n── Round 2: Briefs ─────────────────────────────────")
    round2_turns = run_round2(client, agents, topic, round1_turns, dry_run=args.dry_run)

    print("\n── Synthesis ───────────────────────────────────────")
    transcript = render_transcript(round1_turns, round2_turns)

    # Create output dir before synthesis so brief_raw.txt has a home
    date_str = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')
    out_dir = OUTPUT_ROOT / f"council_{date_str}_{slug}"
    out_dir.mkdir(parents=True, exist_ok=True)

    brief = synthesize(client, transcript, dry_run=args.dry_run, output_dir=out_dir)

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

    out_dir = write_output(slug, round1_turns, round2_turns, brief, metadata)

    print(f"\n── Output ──────────────────────────────────────────")
    print(f"  {out_dir}/")
    print(f"  ├─ transcript.md")
    if brief:
        print(f"  ├─ brief.json")
    print(f"  └─ metadata.json")
    if metadata['james_verdict']:
        print(f"\n  James verdict: {metadata['james_verdict']}")
    if not brief and not args.dry_run:
        print("\n  ⚠  Synthesis failed — check brief_raw.txt")


if __name__ == '__main__':
    main()
```

- [ ] **Step 4: Run full test suite**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 -m pytest tests/test_council.py -v
```

Expected: all 27 tests pass.

- [ ] **Step 5: Smoke test the CLI**

```bash
cd /opt/data/agentic-os-root/workspace/research_synthesis
python3 tools/council.py --list-agents
python3 tools/council.py "AI in healthcare workforce: adoption barriers" --dry-run
```

Expected from `--list-agents`:
```
Research Council Roster
────────────────────────────────────────
  Victoria Chen          Business Strategist            [claude-opus-4-8]
  Marcus Reid            Financial Advisor              [claude-opus-4-8]
  Sophia Alvarez         Marketing & Distribution       [claude-sonnet-4-6]
  Alex Reyes             Social Media Strategist        [claude-sonnet-4-6]
  James Okafor           Product & Content Advisor      [claude-opus-4-8]
  Dana Kowalski          Operations & Automation        [claude-sonnet-4-6]
```

Expected from `--dry-run`: 12 prompt previews printed, no API calls, output directory created with `transcript.md` and `metadata.json` (no `brief.json`).

- [ ] **Step 6: Commit**

```bash
git add tools/council.py tests/test_council.py
git commit -m "feat: output writer, CLI, and full council pipeline"
```
