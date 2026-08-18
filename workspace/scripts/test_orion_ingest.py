#!/usr/bin/env python3
"""Assert-based self-check for orion_ingest.py. Run directly:
    python3 workspace/scripts/test_orion_ingest.py
No framework, no fixtures — one assert per behavior."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def test_feeds_yaml_loads():
    import yaml
    feeds_path = Path(__file__).parent.parent / "research_synthesis" / "intel" / "feeds.yaml"
    data = yaml.safe_load(feeds_path.read_text())
    assert "feeds" in data and len(data["feeds"]) == 8, "expected 8 configured feeds"
    assert "keywords" in data and len(data["keywords"]) >= 12, "expected the full keyword list"
    for f in data["feeds"]:
        assert f["url"].startswith("http"), f"bad url: {f}"
        assert f["category"] in ("Infrastructure", "Frontier Lab", "Open-Source Tooling"), f"bad category: {f}"


def test_parse_reply_extracts_links_per_block():
    from orion_ingest import parse_reply
    reply = (
        "=== https://blog.cloudflare.com/rss/ ===\n"
        "# Cloudflare Blog\n\n"
        "[New serverless inference runtime ships today](https://blog.cloudflare.com/serverless-inference)\n"
        "A short description of the new runtime and its latency characteristics.\n\n"
        "[Unrelated marketing post](https://blog.cloudflare.com/marketing-post)\n"
        "Nothing technical here.\n\n"
        "=== https://openai.com/news/rss.xml ===\n"
        "[New embedding model released](https://openai.com/news/embedding-model)\n"
        "Benchmarks and API pricing details.\n"
    )
    items = parse_reply(reply)
    assert len(items) == 3, f"expected 3 links parsed, got {len(items)}"
    assert items[0]["source_url"] == "https://blog.cloudflare.com/rss/"
    assert items[0]["title"] == "New serverless inference runtime ships today"
    assert items[0]["link"] == "https://blog.cloudflare.com/serverless-inference"
    assert "latency" in items[0]["snippet"]
    assert items[2]["source_url"] == "https://openai.com/news/rss.xml"


def test_filter_by_keywords_keeps_matches_only():
    from orion_ingest import filter_by_keywords
    items = [
        {"title": "New serverless inference runtime", "snippet": "latency drops 40%"},
        {"title": "Unrelated marketing post", "snippet": "Nothing technical here."},
        {"title": "New embedding model released", "snippet": "Benchmarks and API pricing."},
    ]
    kept = filter_by_keywords(items, ["serverless", "embedding"])
    assert len(kept) == 2
    assert {i["title"] for i in kept} == {"New serverless inference runtime", "New embedding model released"}


def test_digest_path_and_exists(tmp_path):
    from orion_ingest import digest_path, digest_exists
    p = digest_path("2026-08-17", tmp_path)
    assert p == tmp_path / "data" / "research" / "orion" / "2026-08-17.md"
    assert digest_exists("2026-08-17", tmp_path) is False
    p.parent.mkdir(parents=True)
    p.write_text("# digest\n")
    assert digest_exists("2026-08-17", tmp_path) is True


def test_build_fetch_message_is_schema_valid():
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.insert(0, str(_Path(__file__).parent.parent.parent / "system" / "scripts"))
    import bus as _bus
    from orion_ingest import build_fetch_message

    msg = build_fetch_message(
        urls=["https://blog.cloudflare.com/rss/", "https://openai.com/news/rss.xml"],
        msg_id="orion-fetch-test-001",
        ts="2026-08-17T06:00:00-06:00",
    )
    errors = _bus._validate_message(msg)
    assert errors == [], f"bus message failed schema validation: {errors}"
    assert "SCRAPE_URLS:" in msg["body"]
    assert "https://blog.cloudflare.com/rss/" in msg["body"]
    assert msg["to"] == "devops.network_coordinator"
    assert msg["thread"] is None


if __name__ == "__main__":
    import tempfile
    test_parse_reply_extracts_links_per_block()
    print("OK: test_parse_reply_extracts_links_per_block")
    test_filter_by_keywords_keeps_matches_only()
    print("OK: test_filter_by_keywords_keeps_matches_only")
    with tempfile.TemporaryDirectory() as td:
        test_digest_path_and_exists(Path(td))
    print("OK: test_digest_path_and_exists")
    test_build_fetch_message_is_schema_valid()
    print("OK: test_build_fetch_message_is_schema_valid")
    test_feeds_yaml_loads()
    print("OK: test_feeds_yaml_loads")
