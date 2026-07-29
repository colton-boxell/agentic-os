import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))
import daemon


def test_deterministic_fetch_logs_per_query_and_per_url(caplog):
    """Each search query and each scrape URL gets its own log line with run_id."""
    with patch.object(daemon, "firecrawl_search", return_value=[
        {"url": "https://a.example", "title": "A", "markdown": "content-a"},
    ]) as mock_search, patch.object(daemon, "firecrawl_scrape", return_value="content-b") as mock_scrape:
        body = "SEARCH_QUERIES:\nsite:example.com widgets\nSCRAPE_URLS:\nhttps://b.example\n"
        with caplog.at_level("INFO", logger="network_coordinator"):
            result = daemon.deterministic_fetch(body, run_id="run-xyz", msg_id="msg-1")

    assert result is not None
    assert mock_search.called and mock_scrape.called
    messages = [r.message for r in caplog.records]
    assert any("run_id='run-xyz'" in m and "op=search" in m and "outcome=ok" in m for m in messages)
    assert any("run_id='run-xyz'" in m and "op=scrape" in m and "outcome=ok" in m and "https://b.example" in m for m in messages)


def test_deterministic_fetch_defaults_run_id_when_absent(caplog):
    """run_id defaults to '' -> logged as '-' when the caller omits it."""
    with patch.object(daemon, "firecrawl_search", return_value=[]), \
         patch.object(daemon, "firecrawl_scrape", return_value=None):
        body = "SCRAPE_URLS:\nhttps://c.example\n"
        with caplog.at_level("INFO", logger="network_coordinator"):
            daemon.deterministic_fetch(body)

    messages = [r.message for r in caplog.records]
    assert any("run_id='-'" in m and "op=scrape" in m and "outcome=empty" in m for m in messages)


def test_send_reply_includes_run_id_in_reply_and_log(tmp_path, caplog):
    """send_reply echoes run_id into the reply message body and the log line."""
    with patch.object(daemon, "BUS_DIR", tmp_path):
        request_msg = {"id": "req-1", "subject": "Test"}
        with caplog.at_level("INFO", logger="network_coordinator"):
            daemon.send_reply("agent.a", request_msg, "the answer", run_id="run-xyz")

        import json
        inbox = tmp_path / "agent.a" / "inbox"
        files = list(inbox.glob("*.json"))
        assert len(files) == 1
        reply = json.loads(files[0].read_text())
        assert reply["run_id"] == "run-xyz"

    assert any("run_id='run-xyz'" in r.message for r in caplog.records)
