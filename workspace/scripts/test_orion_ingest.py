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


if __name__ == "__main__":
    test_feeds_yaml_loads()
    print("OK: test_feeds_yaml_loads")
