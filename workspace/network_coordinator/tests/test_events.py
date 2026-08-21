import logging
import logging.handlers
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import daemon

# daemon.py configures a RotatingFileHandler on the root logger at IMPORT
# TIME (module-level logging.basicConfig), pointed at OS_ROOT's real
# system/logs/network_coordinator.log by default. Every test in this file
# runs daemon.log.info/.warning calls, so without this, every pytest
# invocation writes real lines into the live production log — the same
# class of bug fixed for EVENTS_JSONL_PATH below, but for stdlib logging.
# By the time a test runs, the handler is already bound; only swapping the
# handler instance (not an OS_ROOT env var, which is too late to affect an
# already-executed module-level statement) actually stops the writes.
for _h in list(logging.getLogger().handlers):
    if isinstance(_h, logging.handlers.RotatingFileHandler):
        logging.getLogger().removeHandler(_h)
        _h.close()
        logging.getLogger().addHandler(logging.NullHandler())


@pytest.fixture(autouse=True)
def _isolate_events_jsonl(tmp_path, monkeypatch):
    monkeypatch.setattr(daemon, "EVENTS_JSONL_PATH", tmp_path / "events.jsonl")


def test_deterministic_fetch_logs_per_query_and_per_url(caplog):
    """Each search query and each scrape URL gets its own log line with run_id."""
    with patch.object(daemon, "web_search", return_value=[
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
    with patch.object(daemon, "web_search", return_value=[]), \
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


def test_deterministic_fetch_appends_to_events_jsonl_when_run_id_present(tmp_path):
    events_path = tmp_path / "events.jsonl"
    with patch.object(daemon, "EVENTS_JSONL_PATH", events_path), \
         patch.object(daemon, "web_search", return_value=[
             {"url": "https://a.example", "title": "A", "markdown": "content-a"},
         ]), \
         patch.object(daemon, "firecrawl_scrape", return_value="content-b"):
        body = "SEARCH_QUERIES:\nsite:example.com widgets\nSCRAPE_URLS:\nhttps://b.example\n"
        daemon.deterministic_fetch(body, run_id="run-xyz", msg_id="msg-1", agent="contracting.scanner")

    import json
    lines = [json.loads(l) for l in events_path.read_text().splitlines()]
    assert len(lines) == 2  # one search line + one scrape line
    for line in lines:
        assert line["run_id"] == "run-xyz"
        assert line["agent"] == "contracting.scanner"
        assert line["op"] == "fetch"
        assert line["outcome"] == "ok"
    assert any("op=search" in l["detail"] for l in lines)
    assert any("op=scrape" in l["detail"] and "https://b.example" in l["detail"] for l in lines)


def test_deterministic_fetch_writes_nothing_to_events_jsonl_when_run_id_absent(tmp_path):
    events_path = tmp_path / "events.jsonl"
    with patch.object(daemon, "EVENTS_JSONL_PATH", events_path), \
         patch.object(daemon, "web_search", return_value=[]), \
         patch.object(daemon, "firecrawl_scrape", return_value=None):
        body = "SCRAPE_URLS:\nhttps://c.example\n"
        daemon.deterministic_fetch(body)  # no run_id -> nothing attributable

    assert not events_path.exists()


def test_duckduckgo_search_parses_result_links_and_unwraps_redirect():
    """Real DDG HTML wraps result hrefs in a /l/?uddg= redirect; parser must unwrap it."""
    fake_html = """
    <a href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fa&amp;rut=1" class='result-link'>Example &amp; Co</a>
    <a href="https://direct.example/b" class='result-link'>Direct result</a>
    """
    with patch.object(daemon.urllib.request, "urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = fake_html.encode()
        results = daemon.duckduckgo_search("test query", limit=5)

    assert results == [
        {"url": "https://example.com/a", "title": "Example & Co"},
        {"url": "https://direct.example/b", "title": "Direct result"},
    ]


def test_duckduckgo_search_returns_empty_on_no_matches():
    with patch.object(daemon.urllib.request, "urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b"<html>no results</html>"
        assert daemon.duckduckgo_search("test query") == []


def test_raw_feed_fetch_parses_rss_and_strips_html_from_description():
    rss = b"""<?xml version="1.0"?>
    <rss><channel>
      <item>
        <title>Post One</title>
        <link>https://example.com/one</link>
        <description>&lt;p&gt;Some &lt;b&gt;bold&lt;/b&gt; text&lt;/p&gt;</description>
      </item>
    </channel></rss>
    """
    with patch.object(daemon.urllib.request, "urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = rss
        result = daemon.raw_feed_fetch("https://example.com/feed.rss")

    assert result == "[Post One](https://example.com/one)\nSome bold text"


def test_raw_feed_fetch_parses_atom_and_strips_html_from_summary():
    atom = b"""<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Entry One</title>
        <link href="https://example.com/entry-one"/>
        <summary>&lt;p&gt;Summary text&lt;/p&gt;</summary>
      </entry>
    </feed>
    """
    with patch.object(daemon.urllib.request, "urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = atom
        result = daemon.raw_feed_fetch("https://example.com/feed.atom")

    assert result == "[Entry One](https://example.com/entry-one)\nSummary text"


def test_raw_feed_fetch_returns_empty_for_non_feed_content():
    with patch.object(daemon.urllib.request, "urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b"<html><body>not a feed</body></html>"
        assert daemon.raw_feed_fetch("https://example.com/page.html") == ""


def test_raw_feed_fetch_refuses_non_public_host():
    assert daemon.raw_feed_fetch("http://169.254.169.254/latest/meta-data/") == ""
