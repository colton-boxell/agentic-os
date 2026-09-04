#!/usr/bin/env python3
"""Assert-based self-check for chinook_daily.py. Run directly:
    python3 workspace/scripts/test_chinook_daily.py
No framework, no fixtures — one assert per behavior. Does not call Hermes."""

import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import chinook_daily as cd


def test_layer_rotation_covers_the_full_stack():
    expected = {
        0: "physical", 1: "model", 2: "knowledge", 3: "context",
        4: "execution", 5: "deployment", 6: "application",
    }
    for weekday, layer in expected.items():
        # Monday 2026-08-24 .. Sunday 2026-08-30
        d = date(2026, 8, 24 + weekday)
        assert d.weekday() == weekday
        assert cd.layer_for(d) == layer, f"weekday {weekday} expected {layer}, got {cd.layer_for(d)}"


def test_parse_digest_items_splits_on_h2_and_extracts_source():
    text = (
        "## First story\n"
        "**Source:** https://example.com/a\n"
        "Body text.\n\n"
        "## Second story\n"
        "**Source:** https://example.com/b\n"
        "More body.\n"
    )
    items = cd.parse_digest_items(text)
    assert len(items) == 2
    assert items[0]["title"] == "First story"
    assert items[0]["source"] == "https://example.com/a"
    assert items[1]["source"] == "https://example.com/b"


def test_parse_layer_response_extracts_sources_and_post():
    raw = (
        "===SOURCES===\n"
        "https://example.com/a\n"
        "https://example.com/b\n"
        "===POST===\n"
        "# Title\n\nBody here.\n"
    )
    sources, post = cd.parse_layer_response(raw)
    assert sources == ["https://example.com/a", "https://example.com/b"]
    assert post.startswith("# Title")


def test_parse_layer_response_rejects_missing_markers():
    try:
        cd.parse_layer_response("no markers here")
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass


def test_parse_layer_response_accepts_empty_sources_and_post():
    # The exact string that crashed chinook_daily on 2026-09-01: the prompt
    # tells the model to emit an empty SOURCES list when nothing fits the
    # day's layer, and the parser must accept that, not raise.
    sources, post = cd.parse_layer_response("===SOURCES===\n===POST===")
    assert sources == []
    assert post == ""


def test_ledger_round_trips_and_filters_used_sources(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        ledger_path = Path(tmp) / "chinook_used_sources.json"
        monkeypatch.setattr(cd, "LEDGER_PATH", ledger_path)

        assert cd.load_ledger() == {}
        cd.save_ledger({"https://example.com/a": "2026-08-23"})
        assert cd.load_ledger() == {"https://example.com/a": "2026-08-23"}


def test_collect_window_items_skips_used_sources_and_missing_days(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        digest_dir = Path(tmp)
        (digest_dir / "2026-08-23.md").write_text(
            "## Story A\n**Source:** https://example.com/a\nBody.\n\n"
            "## Story B\n**Source:** https://example.com/b\nBody.\n"
        )
        # 2026-08-22.md deliberately absent — must not raise.
        monkeypatch.setattr(cd, "DIGEST_DIR", digest_dir)

        items = cd.collect_window_items(date(2026, 8, 23), {"https://example.com/a": "2026-08-20"})
        assert len(items) == 1
        assert items[0]["source"] == "https://example.com/b"


def test_collect_window_items_caps_by_byte_budget(monkeypatch):
    # Regression for the Aug 24 crash: a full 7-day window (~20KB/day of
    # Orion digests) built a prompt over Linux's ~128KB argv limit, and
    # call_hermes() has no way to pass it except as a single argv element.
    with tempfile.TemporaryDirectory() as tmp:
        digest_dir = Path(tmp)
        one_item = "## Story {n}\n**Source:** https://example.com/{n}\n" + ("word " * 4000) + "\n\n"
        for offset in range(7):
            d = date(2026, 8, 23) - timedelta(days=offset)
            text = "".join(one_item.format(n=f"{offset}-{i}") for i in range(3))
            (digest_dir / f"{d.isoformat()}.md").write_text(text)
        monkeypatch.setattr(cd, "DIGEST_DIR", digest_dir)
        monkeypatch.setattr(cd, "MAX_DIGEST_BYTES", 90_000)

        items = cd.collect_window_items(date(2026, 8, 23), {})
        prompt = cd.build_prompt("application", items)
        assert len(prompt.encode()) < 131_072, "prompt exceeds the argv limit"
        assert len(items) > 0, "budget must never drop every item"
        # Newest day's items must survive the cap, not get truncated away.
        assert any(it["source"] == "https://example.com/0-0" for it in items)


def test_enforce_limit_hard_truncates_and_tags_url():
    url = "https://chinook.example/daily/2026-08-23/"
    long_text = "word " * 200
    out = cd.enforce_limit(long_text, url, 280, "x", "chinook_daily")
    tagged = cd.utm_url(url, "x", "chinook_daily")
    assert out.endswith(tagged)
    assert len(out) <= 280 + 1  # +1 tolerance for the trailing newline before url is folded in


def test_enforce_limit_leaves_short_text_alone_but_still_tags():
    url = "https://chinook.example/daily/2026-08-23/"
    out = cd.enforce_limit(f"short\n{url}", url, 280, "x", "chinook_daily")
    assert out == f"short\n{cd.utm_url(url, 'x', 'chinook_daily')}"


def test_enforce_limit_with_no_limit_still_tags_and_never_truncates():
    url = "https://chinook.example/daily/2026-08-23/"
    long_text = "word " * 200
    out = cd.enforce_limit(f"{long_text}\n{url}", url, None, "linkedin", "chinook_daily")
    tagged = cd.utm_url(url, "linkedin", "chinook_daily")
    assert out == f"{long_text.rstrip()}\n{tagged}"


def test_enforce_limit_budgets_for_postiz_amp_inflation():
    # Postiz measures posted length after HTML-serializing content, which
    # turns each literal "&" into "&amp;" (+4 chars) without decoding it back
    # for plain-text posts. utm_url always emits 2 "&"s, so the raw output
    # here must leave at least 8 chars of headroom under the limit.
    url = "https://chinook.example/daily/2026-08-23/"
    long_text = "word " * 200
    limit = 300
    out = cd.enforce_limit(long_text, url, limit, "bluesky", "chinook_daily")
    assert out.count("&") == 2
    assert len(out) + 2 * 4 <= limit + 1  # +1 tolerance, matches the other tests


def test_utm_url_tags_source_medium_campaign():
    tagged = cd.utm_url("https://chinook.example/daily/2026-08-23/", "bluesky", "chinook_daily")
    assert "utm_source=bluesky" in tagged
    assert "utm_medium=social" in tagged
    assert "utm_campaign=chinook_daily" in tagged


if __name__ == "__main__":
    import inspect

    class _FakeMonkeypatch:
        def __init__(self):
            self._orig = []

        def setattr(self, obj, name, value):
            self._orig.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)

        def undo(self):
            for obj, name, value in reversed(self._orig):
                setattr(obj, name, value)

    tests = [
        (name, fn) for name, fn in vars(sys.modules[__name__]).items()
        if name.startswith("test_") and callable(fn)
    ]
    failed = 0
    for name, fn in tests:
        mp = _FakeMonkeypatch()
        try:
            if "monkeypatch" in inspect.signature(fn).parameters:
                fn(mp)
            else:
                fn()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
        finally:
            mp.undo()
    if failed:
        print(f"{failed}/{len(tests)} failed")
        sys.exit(1)
    print(f"{len(tests)}/{len(tests)} passed")
