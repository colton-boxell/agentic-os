# tests/test_council.py
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

import pytest

# Add tools/ to path so we can import council directly
sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))

import council
import anthropic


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
        "research.alex": {
            "name": "Alex Reyes",
            "role": "Social Media Strategist",
            "soul": "/fake/social/SOUL.md",
            "project": "research_synthesis",
        },
        "research.james": {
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
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert len(agents) == 6
    ids = [a.id for a in agents]
    assert "research.victoria" in ids
    assert "career.jordan" not in ids


def test_load_agents_order():
    soul_content = fake_soul("research.victoria")
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert [a.id for a in agents] == council.COUNCIL_ORDER


def test_load_agents_model_assignments():
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        agents = council.load_agents()

    by_id = {a.id: a for a in agents}
    assert by_id["research.victoria"].model == "claude-opus-4-8"
    assert by_id["research.marcus"].model == "claude-opus-4-8"
    assert by_id["research.james"].model == "claude-opus-4-8"
    assert by_id["research.sophia"].model == "claude-sonnet-4-6"
    assert by_id["research.alex"].model == "claude-sonnet-4-6"
    assert by_id["research.dana"].model == "claude-sonnet-4-6"


def test_load_agents_missing_soul_raises():
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="research.victoria"):
            council.load_agents()


# ── Round 1 ──────────────────────────────────────────────────────────────────

def make_agent(agent_id: str, model: str = "claude-opus-4-8") -> council.CouncilAgent:
    name_map = {
        "research.victoria": ("Victoria Chen", "Business Strategist"),
        "research.marcus":   ("Marcus Reid", "Financial Advisor"),
        "research.sophia":   ("Sophia Alvarez", "Marketing & Distribution"),
        "research.alex":     ("Alex Reyes", "Social Media Strategist"),
        "research.james":    ("James Okafor", "Product & Content Advisor"),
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


def test_call_api_raises_immediately_on_4xx():
    agent = make_agent("research.victoria")
    mock_client = MagicMock()
    err = anthropic.APIStatusError(
        "bad request", response=MagicMock(status_code=400), body={}
    )
    mock_client.messages.create.side_effect = err

    with pytest.raises(anthropic.APIStatusError):
        council._call_api(mock_client, agent, "system", [{"role": "user", "content": "hi"}], retry=1)

    # Must not retry — only one call made despite retry=1
    assert mock_client.messages.create.call_count == 1


def test_run_round1_dry_run_skips_api():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    mock_client = MagicMock()

    turns = council.run_round1(mock_client, agents, "test topic", dry_run=True)

    mock_client.messages.create.assert_not_called()
    assert len(turns) == 6
    assert all(t.content == '[DRY RUN]' for t in turns)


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
    agent = make_agent("research.james")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Soul of James Okafor" in system


def test_round2_victoria_gets_framing_instruction():
    agent = make_agent("research.victoria")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Open with a single sentence" in system and "frames" in system.lower()


def test_round2_james_gets_verdict_instruction():
    agent = make_agent("research.james")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" in system
    assert "PASS" in system


@pytest.mark.parametrize("agent_id", [
    "research.marcus",
    "research.sophia",
    "research.alex",
    "research.dana",
])
def test_round2_non_special_agents_lack_extra_instructions(agent_id):
    agent = make_agent(agent_id, model="claude-sonnet-4-6" if agent_id != "research.marcus" else "claude-opus-4-8")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" not in system
    assert "framing sentence" not in system.lower()
    assert "Open with" not in system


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


def test_synthesize_rejects_malformed_section_outline(tmp_path):
    bad_response = json.dumps({
        "executive_summary": "<p>Summary.</p>",
        "key_takeaways": ["Takeaway."],
        "section_outline": [{"title": "S1"}],  # missing "scope"
    })
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response(bad_response)

    with patch("pathlib.Path.read_text", return_value="strategy"), \
         patch("council.OUTPUT_ROOT", tmp_path):
        result = council.synthesize(mock_client, "transcript", output_dir=tmp_path)

    assert result is None
    assert (tmp_path / "brief_raw.txt").exists()


def test_synthesize_returns_none_on_api_error():
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = Exception("network error")

    with patch("pathlib.Path.read_text", return_value="strategy"):
        result = council.synthesize(mock_client, "transcript")

    assert result is None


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


def test_call_api_round1_uses_512_tokens():
    agent = make_agent("research.victoria")
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("Question?")
    council._call_api(mock_client, agent, "system", [{"role": "user", "content": "hi"}], max_tokens=512)
    call_kwargs = mock_client.messages.create.call_args[1]
    assert call_kwargs["max_tokens"] == 512


def test_call_api_round2_uses_larger_token_budget():
    agent = make_agent("research.james")
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("Brief content.")
    council._call_api(mock_client, agent, "system", [{"role": "user", "content": "hi"}], max_tokens=1536)
    call_kwargs = mock_client.messages.create.call_args[1]
    assert call_kwargs["max_tokens"] == 1536


def test_run_round2_passes_larger_token_budget():
    agents = [make_agent("research.james")]
    r1_turns = [council.AgentTurn("research.james", "James Okafor", 1, content="A question?")]
    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_response("Brief. Quality verdict: PASS — good.")
    council.run_round2(mock_client, agents, "test topic", r1_turns)
    call_kwargs = mock_client.messages.create.call_args[1]
    assert call_kwargs["max_tokens"] >= 1024


# ── CLI ───────────────────────────────────────────────────────────────────────

def test_list_agents_prints_all_six(capsys):
    with patch("council.MANIFEST_PATH") as _mp, \
         patch("builtins.open", mock_open(read_data=json.dumps(FAKE_MANIFEST))), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        _mp.read_text.return_value = json.dumps(FAKE_MANIFEST)
        council.print_agent_roster()

    out = capsys.readouterr().out
    for name in ["Victoria Chen", "Marcus Reid", "Sophia Alvarez",
                 "Alex Reyes", "James Okafor", "Dana Kowalski"]:
        assert name in out
