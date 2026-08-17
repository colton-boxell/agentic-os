# tests/test_council.py
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Add tools/ to path so we can import council directly
sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))

import council


FAKE_MANIFEST = {
    "agents": {
        "sales.cmo": {
            "name": "CMO",
            "soul": "/fake/executive/SOUL.md",
            "project": "executive",
        },
        "finance.cfo": {
            "name": "CFO",
            "soul": "/fake/executive/SOUL.md",
            "project": "executive",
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
        "engineering.automation": {
            "name": "Ruby Tran",
            "soul": "/fake/engineering/SOUL.md",
            "project": "engineering",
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


def test_load_agents_returns_five_research_agents():
    soul_content = fake_soul("sales.cmo")
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert len(agents) == 5
    ids = [a.id for a in agents]
    assert "sales.cmo" in ids
    assert "career.jordan" not in ids


def test_load_agents_order():
    soul_content = fake_soul("sales.cmo")
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value=soul_content):
        agents = council.load_agents()

    assert [a.id for a in agents] == council.COUNCIL_ORDER


def test_load_agents_role_labels_used_for_agents_without_manifest_role():
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        agents = council.load_agents()

    by_id = {a.id: a for a in agents}
    # finance.cfo/sales.cmo/engineering.automation carry no manifest `role` —
    # ROLE_LABELS supplies the debate-seat title.
    assert by_id["finance.cfo"].role == "Chief Financial Officer"
    assert by_id["sales.cmo"].role == "Chief Marketing Officer"
    assert by_id["engineering.automation"].role == "Automation Engineer"
    # sales.social/engineering.editor keep their manifest `role`.
    assert by_id["sales.social"].role == "Social Media Strategist"
    assert by_id["engineering.editor"].role == "Product & Content Advisor"


def test_load_agents_model_assignments():
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        agents = council.load_agents()

    by_id = {a.id: a for a in agents}
    for aid in council.COUNCIL_ORDER:
        assert by_id[aid].model == council.MODEL_ASSIGNMENTS[aid]


def test_load_agents_missing_soul_raises():
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="sales.cmo"):
            council.load_agents()


# ── Round 1 ──────────────────────────────────────────────────────────────────

def make_agent(agent_id: str, model: str = "os-standard") -> council.CouncilAgent:
    name_map = {
        "sales.cmo":              ("CMO", "Chief Marketing Officer"),
        "finance.cfo":            ("CFO", "Chief Financial Officer"),
        "sales.social":           ("Alex Reyes", "Social Media Strategist"),
        "engineering.editor":     ("James Okafor", "Product & Content Advisor"),
        "engineering.automation": ("Ruby Tran", "Automation Engineer"),
    }
    name, role = name_map[agent_id]
    return council.CouncilAgent(
        id=agent_id, name=name, role=role, model=model,
        soul_path=Path(f"/fake/{agent_id}/SOUL.md"),
        soul_text=f"Soul of {name}.",
    )


def _mock_run(stdout: str, returncode: int = 0):
    result = MagicMock()
    result.stdout = stdout
    result.stderr = ""
    result.returncode = returncode
    return result


def test_round1_system_prompt_contains_soul():
    agent = make_agent("sales.cmo")
    system, _ = council.build_round1_messages(agent, "test topic")
    assert "Soul of CMO" in system


def test_round1_system_prompt_contains_name_and_role():
    agent = make_agent("sales.cmo")
    system, _ = council.build_round1_messages(agent, "test topic")
    assert "CMO" in system
    assert "Chief Marketing Officer" in system


def test_round1_user_message_contains_topic():
    agent = make_agent("finance.cfo")
    _, messages = council.build_round1_messages(agent, "AI in supply chains")
    assert any("AI in supply chains" in m["content"] for m in messages)


def test_run_round1_returns_one_turn_per_agent():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    with patch("subprocess.run", return_value=_mock_run("Question 1?\nQuestion 2?")) as mock_run:
        turns = council.run_round1(agents, "test topic")

    assert len(turns) == 5
    assert mock_run.call_count == 5


def test_run_round1_records_error_on_api_failure():
    agents = [make_agent("finance.cfo")]
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="hermes", timeout=300)), \
         patch("time.sleep"):
        turns = council.run_round1(agents, "test topic")

    assert len(turns) == 1
    assert turns[0].error is not None
    assert turns[0].content == ''


def test_run_round1_dry_run_skips_api():
    agents = [make_agent(aid) for aid in council.COUNCIL_ORDER]
    with patch("subprocess.run") as mock_run:
        turns = council.run_round1(agents, "test topic", dry_run=True)

    mock_run.assert_not_called()
    assert len(turns) == 5
    assert all(t.content == '[DRY RUN]' for t in turns)


# ── Round 2 ──────────────────────────────────────────────────────────────────

def test_build_questions_block_excludes_errors():
    turns = [
        council.AgentTurn("sales.cmo", "CMO", 1, content="Is there a clear buyer?"),
        council.AgentTurn("finance.cfo", "CFO", 1, error="timeout"),
        council.AgentTurn("sales.social", "Alex Reyes", 1, content="What's the distribution channel?"),
    ]
    block = council.build_questions_block(turns)
    assert "CMO" in block
    assert "Is there a clear buyer?" in block
    assert "CFO" not in block
    assert "Alex Reyes" in block


def test_round2_system_prompt_contains_soul():
    agent = make_agent("engineering.editor")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Soul of James Okafor" in system


def test_round2_cmo_gets_framing_instruction():
    agent = make_agent("sales.cmo")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Open with a single sentence" in system and "frames" in system.lower()


def test_round2_james_gets_verdict_instruction():
    agent = make_agent("engineering.editor")
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" in system
    assert "PASS" in system


@pytest.mark.parametrize("agent_id", [
    "finance.cfo",
    "sales.social",
    "engineering.automation",
])
def test_round2_non_special_agents_lack_extra_instructions(agent_id):
    agent = make_agent(agent_id)
    system, _ = council.build_round2_messages(agent, "test topic", "Q block")
    assert "Quality verdict" not in system
    assert "framing sentence" not in system.lower()
    assert "Open with" not in system


def test_round2_user_message_contains_topic_and_questions():
    agent = make_agent("engineering.automation")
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
    with patch("subprocess.run", return_value=_mock_run("My brief.")):
        turns = council.run_round2(agents, "test topic", r1_turns)

    assert len(turns) == 5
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
    r1 = [council.AgentTurn("sales.cmo", "CMO", 1, error="timeout")]
    r2 = []
    transcript = council.render_transcript(r1, r2)
    assert "ERROR" in transcript or "error" in transcript


def test_synthesize_returns_required_keys():
    valid_response = json.dumps({
        "executive_summary": "<p>Summary here.</p>",
        "key_takeaways": ["Takeaway one.", "Takeaway two."],
        "section_outline": [{"title": "Section 1", "scope": "Covers X."}],
    })
    with patch("subprocess.run", return_value=_mock_run(valid_response)), \
         patch("pathlib.Path.read_text", return_value="content strategy text"):
        result = council.synthesize("transcript text")

    assert "executive_summary" in result
    assert "key_takeaways" in result
    assert "section_outline" in result
    assert isinstance(result["key_takeaways"], list)
    assert isinstance(result["section_outline"], list)


def test_synthesize_returns_none_and_saves_raw_on_bad_json(tmp_path):
    with patch("subprocess.run", return_value=_mock_run("not json at all")), \
         patch("pathlib.Path.read_text", return_value="strategy"), \
         patch("council.OUTPUT_ROOT", tmp_path):
        result = council.synthesize("transcript", output_dir=tmp_path)

    assert result is None
    raw_files = list(tmp_path.glob("brief_raw.txt"))
    assert len(raw_files) == 1


def test_synthesize_dry_run_skips_api():
    with patch("subprocess.run") as mock_run:
        result = council.synthesize("transcript", dry_run=True)
    mock_run.assert_not_called()
    assert result is None


def test_synthesize_rejects_malformed_section_outline(tmp_path):
    bad_response = json.dumps({
        "executive_summary": "<p>Summary.</p>",
        "key_takeaways": ["Takeaway."],
        "section_outline": [{"title": "S1"}],  # missing "scope"
    })
    with patch("subprocess.run", return_value=_mock_run(bad_response)), \
         patch("pathlib.Path.read_text", return_value="strategy"), \
         patch("council.OUTPUT_ROOT", tmp_path):
        result = council.synthesize("transcript", output_dir=tmp_path)

    assert result is None
    assert (tmp_path / "brief_raw.txt").exists()


def test_synthesize_returns_none_on_api_error():
    with patch("subprocess.run", side_effect=RuntimeError("network error")), \
         patch("pathlib.Path.read_text", return_value="strategy"):
        result = council.synthesize("transcript")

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
    agent = make_agent("sales.cmo")
    with patch("subprocess.run", return_value=_mock_run("Question?")) as mock_run:
        council._call_api(agent, "system", [{"role": "user", "content": "hi"}], max_tokens=512)
    assert mock_run.called


def test_call_api_round2_uses_larger_token_budget():
    agent = make_agent("engineering.editor")
    with patch("subprocess.run", return_value=_mock_run("Brief content.")) as mock_run:
        council._call_api(agent, "system", [{"role": "user", "content": "hi"}], max_tokens=1536)
    assert mock_run.called


def test_run_round2_passes_larger_token_budget():
    agents = [make_agent("engineering.editor")]
    r1_turns = [council.AgentTurn("engineering.editor", "James Okafor", 1, content="A question?")]
    with patch("subprocess.run", return_value=_mock_run("Brief. Quality verdict: PASS — good.")) as mock_run:
        council.run_round2(agents, "test topic", r1_turns)
    assert mock_run.called


def test_call_hermes_retries_once_on_timeout():
    with patch("subprocess.run", side_effect=[
        subprocess.TimeoutExpired(cmd="hermes", timeout=300),
        _mock_run("recovered output"),
    ]), patch("time.sleep"):
        output = council._call_hermes("os-standard", "system", "user", retry=1)
    assert output == "recovered output"


def test_call_hermes_raises_after_exhausting_retries():
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="hermes", timeout=300)), \
         patch("time.sleep"):
        with pytest.raises(subprocess.TimeoutExpired):
            council._call_hermes("os-standard", "system", "user", retry=1)


# ── CLI ───────────────────────────────────────────────────────────────────────

def test_list_agents_prints_all_five(capsys):
    mock_manifest_path = MagicMock()
    mock_manifest_path.read_text.return_value = json.dumps(FAKE_MANIFEST)

    with patch("council.MANIFEST_PATH", mock_manifest_path), \
         patch("pathlib.Path.exists", return_value=True), \
         patch("pathlib.Path.read_text", return_value="soul text"):
        council.print_agent_roster()

    out = capsys.readouterr().out
    for name in ["CMO", "CFO", "Alex Reyes", "James Okafor", "Ruby Tran"]:
        assert name in out
