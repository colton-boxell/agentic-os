# Orion Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Orion, a third agent to `workspace/research_synthesis/`, that ingests 8 fixed technical RSS feeds via Ren's relay, filters for infra/orchestration signal, writes a daily digest, and files Kanban proposals for platform-relevant trends.

**Architecture:** A python core (`orion_ingest.py`) with pure, independently-testable functions — reply parsing, keyword filtering, idempotency check, bus-message building — orchestrated by a thin `orion_ingest.sh` cron wrapper that sources `common.sh`. Network access happens only by handing a `deterministic_fetch` bus message to Ren (`devops.network_coordinator`) and polling for the reply; there is no direct HTTP call anywhere in Orion's code.

**Tech Stack:** Python 3 stdlib only (`re`, `json`, `pathlib`, `subprocess`, `datetime`, `time`) — no `feedparser`, no `agent-reach`, no new pip dependency. Bash wrapper uses `system/scripts/lib/common.sh`. Hermes CLI (`/opt/hermes/.venv/bin/hermes`) for the one synthesis call.

**Spec:** `docs/superpowers/specs/2026-08-17-orion-agent-design.md`

## Global Constraints

- No direct network calls from Orion's code — every fetch goes through `devops.network_coordinator` via a `deterministic_fetch` bus message (body contains `SCRAPE_URLS:`).
- No new pip/system dependency (`agent-reach`, `feedparser` explicitly rejected in the spec).
- One digest file per calendar day at `data/research/orion/<date>.md` — this is both the output and the idempotency gate (skip whole run if it already exists).
- Scale bound: 8 fixed feed URLs, 1 Ren fetch + 1 Hermes call per run, cap digest at 40 items/run.
- `agent_id: engineering.orion`, division `engineering`, reports_to `engineering.lead`, boundaries `advisory_only`, `no_autonomous_publication`, `no_direct_network_access`.
- Bus messages must satisfy `system/bus/schema.json`: required fields `id, from, to, subject, body, thread, type, ts`; `ts` is ISO-8601 with `America/Edmonton` offset; `type` must be one of the schema enum (`request` for the fetch message, `task_proposal` is emitted via `bus.py propose`, not built by hand).

---

### Task 1: Feed config, agent identity files, PROJECT.yaml registration

**Files:**
- Create: `workspace/research_synthesis/intel/feeds.yaml`
- Create: `workspace/research_synthesis/intel/SOUL.md`
- Create: `workspace/research_synthesis/intel/MEMORY.md`
- Create: `workspace/research_synthesis/intel/LEARNINGS.md`
- Modify: `workspace/research_synthesis/PROJECT.yaml`
- Test: `workspace/scripts/test_orion_ingest.py` (created here, extended in later tasks)

**Interfaces:**
- Produces: `feeds.yaml` schema consumed by Task 2/3 — a YAML list under key `feeds`, each item `{url: str, category: str}`, plus a top-level `keywords: [str, ...]` list.

- [ ] **Step 1: Write `feeds.yaml`**

```yaml
# workspace/research_synthesis/intel/feeds.yaml
keywords:
  - orchestration
  - pipeline
  - latency
  - inference
  - scaling
  - agent
  - vector database
  - embedding
  - self-hosted
  - serverless
  - compute
  - api update

feeds:
  - url: "https://aws.amazon.com/blogs/machine-learning/feed/"
    category: "Infrastructure"
  - url: "https://cloud.google.com/blog/topics/ai-ml/rss"
    category: "Infrastructure"
  - url: "https://azure.microsoft.com/en-us/blog/topics/artificial-intelligence/feed/"
    category: "Infrastructure"
  - url: "https://blog.cloudflare.com/rss/"
    category: "Infrastructure"
  - url: "https://huggingface.co/blog/feed.xml"
    category: "Open-Source Tooling"
  - url: "https://news.ycombinator.com/rss"
    category: "Open-Source Tooling"
  - url: "https://openai.com/news/rss.xml"
    category: "Frontier Lab"
  - url: "https://deepmind.google/blog/rss.xml"
    category: "Frontier Lab"
```

- [ ] **Step 2: Write `intel/SOUL.md`**

```markdown
# Orion — AI/Infra News Intel

## Identity

**Agent Name:** Orion
**Role:** Technical News & Infra Trend Monitor
**Parent Project:** research_synthesis
**Reports To:** engineering.lead

---

## Purpose

Orion watches a fixed set of cloud, frontier-lab, and open-source engineering
feeds for high-signal infrastructure and orchestration content — the kind of
material that feeds James Okafor's research synthesis work and Alex Reyes's
content pipeline, and that occasionally points at a technology this platform
itself should adopt.

## Core Responsibilities

### 1. Daily Ingestion
- Relay a fetch request for all 8 configured feeds through Ren
  (`devops.network_coordinator`) — never fetch directly.
- Filter fetched items against the keyword list in `feeds.yaml`.

### 2. Synthesis
- For every surviving item, produce a 1-2 sentence technical takeaway and a
  note on relevance to backend automated workflows / digital infrastructure.

### 3. Self-Improvement Signal
- Flag items that suggest a concrete platform upgrade (a new orchestration
  pattern, a framework release worth adopting) and file them as Kanban task
  proposals for board review. Orion never applies a change itself.

<!-- PROTECTED -->
## What I won't do

I never make an HTTP request myself. Every fetch is a bus message to Ren; if
Ren doesn't reply within the timeout, I skip the run rather than improvise a
fetch of my own. I don't publish anything — my output is a digest file and
proposal messages, both for human/downstream-agent review.
<!-- /PROTECTED -->
```

- [ ] **Step 3: Write empty stub `intel/MEMORY.md` and `intel/LEARNINGS.md`**

`MEMORY.md`: empty file (matches the `product/MEMORY.md` convention — starts empty, agent appends over time).

`LEARNINGS.md`:
```markdown
# Orion — Learnings Log
*Agent: Technical News & Infra Trend Monitor | Initialized: 2026-08-17*

---

## How This Log Works

Every time a Orion digest item or platform-relevance proposal is rejected,
modified, or validated by a human decision, an entry is logged here.

**Feedback types:**
- `REJECTION` — Human declined to act on a proposal
- `MODIFICATION` — Human accepted a proposal but changed it before acting
- `FLAGGING` — Human identified a false positive (irrelevant item flagged relevant)
- `POSITIVE` — Proposal accepted and led to a real platform change

**Rule lifecycle:**
`Proposed` → `Under Human Review` → `Approved` → `Integrated into SOUL.md`
```

- [ ] **Step 4: Register Orion in `workspace/research_synthesis/PROJECT.yaml`**

Add this entry to the existing `agents:` list (after `engineering.editor`):

```yaml
  - agent_id: engineering.orion
    name: Orion
    soul: intel/SOUL.md
    memory: intel/MEMORY.md
    learnings: intel/LEARNINGS.md
    capabilities:
      - technical_news_monitoring
      - infra_trend_filtration
      - research_input_synthesis
    boundaries:
      - advisory_only
      - no_autonomous_publication
      - no_direct_network_access
    schedule: "0 6 * * *"
    script: /opt/data/agentic-os-root/workspace/scripts/orion_ingest.sh
    idempotency_key: "one digest per calendar day; skip run if data/research/orion/<date>.md exists"
    recovery_behavior: retry_safe
    scale_bound: "8 fixed feed URLs, 1 Ren fetch + 1 Hermes call/run, max 40 digest items/day"
    tools:
      - hermes_plain
    category: business
    division: engineering
    reports_to: engineering.lead
    persona: Orion
    invoke:
      script: /opt/data/agentic-os-root/workspace/scripts/orion_ingest.sh
```

- [ ] **Step 5: Create the test file skeleton**

```python
# workspace/scripts/test_orion_ingest.py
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
```

- [ ] **Step 6: Run the test to verify it passes**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: `OK: test_feeds_yaml_loads`

- [ ] **Step 7: Commit**

```bash
git add workspace/research_synthesis/intel/ workspace/research_synthesis/PROJECT.yaml workspace/scripts/test_orion_ingest.py
git commit -m "feat(orion): add agent identity, feed config, PROJECT.yaml registration"
```

---

### Task 2: Reply parser + keyword filter (pure functions)

**Files:**
- Create: `workspace/scripts/orion_ingest.py`
- Modify: `workspace/scripts/test_orion_ingest.py`

**Interfaces:**
- Consumes: nothing from Task 1 code (feeds.yaml is read by Task 3/5, not here).
- Produces:
  - `parse_reply(reply_body: str) -> list[dict]` — each dict has keys `source_url` (the `=== <url> ===` block header), `title` (str), `link` (str), `snippet` (str, up to 300 chars of surrounding text).
  - `filter_by_keywords(items: list[dict], keywords: list[str]) -> list[dict]` — keeps items whose `title + " " + snippet` contains any keyword (case-insensitive substring).

- [ ] **Step 1: Write the failing tests**

Add to `test_orion_ingest.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: `ModuleNotFoundError: No module named 'orion_ingest'` (or `ImportError`) since the module doesn't exist yet.

- [ ] **Step 3: Implement `parse_reply` and `filter_by_keywords`**

```python
#!/usr/bin/env python3
"""orion_ingest.py — core logic for the Orion news-intel agent.

Fetches nothing directly: every network access is a bus message to Ren
(devops.network_coordinator). This module holds the pure parsing/filtering
logic plus the bus/Hermes orchestration built up over Tasks 2-4.
"""

import re

_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\)]+)\)")
_BLOCK_HEADER_RE = re.compile(r"^=== (\S+) ===\s*$", re.MULTILINE)


def parse_reply(reply_body: str) -> list[dict]:
    """Split a Ren deterministic_fetch reply into per-source blocks and pull
    every markdown link out of each block as a candidate item. The snippet is
    the text immediately following the link line, up to the next link or
    block boundary — a heuristic, not a real feed parser (see spec: 'Known
    ceiling', Firecrawl's markdown conversion doesn't preserve feed XML
    structure)."""
    items = []
    headers = list(_BLOCK_HEADER_RE.finditer(reply_body))
    for i, h in enumerate(headers):
        source_url = h.group(1)
        block_start = h.end()
        block_end = headers[i + 1].start() if i + 1 < len(headers) else len(reply_body)
        block = reply_body[block_start:block_end]

        links = list(_LINK_RE.finditer(block))
        for j, m in enumerate(links):
            title, link = m.group(1), m.group(2)
            snippet_start = m.end()
            snippet_end = links[j + 1].start() if j + 1 < len(links) else len(block)
            snippet = block[snippet_start:snippet_end].strip()[:300]
            items.append({
                "source_url": source_url,
                "title": title,
                "link": link,
                "snippet": snippet,
            })
    return items


def filter_by_keywords(items: list[dict], keywords: list[str]) -> list[dict]:
    """Keep items whose title+snippet contains any keyword (case-insensitive
    substring match)."""
    lowered_keywords = [k.lower() for k in keywords]
    kept = []
    for item in items:
        haystack = f"{item['title']} {item['snippet']}".lower()
        if any(k in haystack for k in lowered_keywords):
            kept.append(item)
    return kept


if __name__ == "__main__":
    pass
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: both new tests print `OK` (update the `__main__` block at the bottom of `test_orion_ingest.py` to call all three test functions in sequence and print `OK: <name>` after each).

- [ ] **Step 5: Commit**

```bash
git add workspace/scripts/orion_ingest.py workspace/scripts/test_orion_ingest.py
git commit -m "feat(orion): add reply parser and keyword filter"
```

---

### Task 3: Idempotency check + bus fetch-message builder

**Files:**
- Modify: `workspace/scripts/orion_ingest.py`
- Modify: `workspace/scripts/test_orion_ingest.py`

**Interfaces:**
- Consumes: nothing new from Task 2.
- Produces:
  - `digest_path(date_str: str, os_root: Path) -> Path` — returns `<os_root>/data/research/orion/<date_str>.md`.
  - `digest_exists(date_str: str, os_root: Path) -> bool`.
  - `build_fetch_message(urls: list[str], msg_id: str, ts: str) -> dict` — a bus message dict with `id=msg_id`, `from="engineering.orion"`, `to="devops.network_coordinator"`, `subject="Orion daily feed fetch"`, `body` containing `"SCRAPE_URLS:\n" + "\n".join(urls)`, `thread=None`, `type="request"`, `ts=ts`. This dict is schema-valid per `system/bus/schema.json` (checked in the test by importing `_validate_message` from `system/scripts/bus.py`).

- [ ] **Step 1: Write the failing tests**

```python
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
```

Note: `tmp_path` here is a plain pytest-style fixture name used for readability, but since these tests run without a framework, wire it manually in the `__main__` block using `tempfile.TemporaryDirectory()` — see Step 3.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: `ImportError: cannot import name 'digest_path'` (functions don't exist yet).

- [ ] **Step 3: Implement, and wire tmp_path manually in the runner**

Add to `orion_ingest.py`:

```python
from pathlib import Path


def digest_path(date_str: str, os_root: Path) -> Path:
    return Path(os_root) / "data" / "research" / "orion" / f"{date_str}.md"


def digest_exists(date_str: str, os_root: Path) -> bool:
    return digest_path(date_str, os_root).exists()


def build_fetch_message(urls: list[str], msg_id: str, ts: str) -> dict:
    body = "SCRAPE_URLS:\n" + "\n".join(urls)
    return {
        "id": msg_id,
        "from": "engineering.orion",
        "to": "devops.network_coordinator",
        "subject": "Orion daily feed fetch",
        "body": body,
        "thread": None,
        "type": "request",
        "ts": ts,
    }
```

Update `test_orion_ingest.py`'s `__main__` block:

```python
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
```

(Remove the old bottom-of-file `test_feeds_yaml_loads()`-only block from Task 1 and replace with this one.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: 5 `OK:` lines, no traceback.

- [ ] **Step 5: Commit**

```bash
git add workspace/scripts/orion_ingest.py workspace/scripts/test_orion_ingest.py
git commit -m "feat(orion): add idempotency check and bus fetch-message builder"
```

---

### Task 4: Bus send/poll, Hermes synthesis, digest writer, proposal emission

**Files:**
- Modify: `workspace/scripts/orion_ingest.py`

**Interfaces:**
- Consumes: `build_fetch_message` (Task 3), `parse_reply`/`filter_by_keywords` (Task 2), `digest_path`/`digest_exists` (Task 3).
- Produces:
  - `send_fetch_request(msg: dict, os_root: Path) -> bool` — writes `msg` to a temp file, runs `python3 <os_root>/system/scripts/bus.py send <tmpfile>` via `subprocess.run`, returns `True` on `SENT:` in stdout / exit 0, else `False`.
  - `poll_for_reply(thread_id: str, os_root: Path, timeout_s: int = 600, interval_s: int = 20) -> str | None` — polls `<os_root>/system/bus/engineering.orion/inbox/*.json` for a message whose `thread == thread_id`, returns its `body`, or `None` on timeout.
  - `synthesize_batch(items: list[dict], category_by_url: dict[str, str], hermes_bin: str) -> list[dict]` — calls Hermes once, returns items enriched with `category`, `takeaway`, `integration_relevance`, `platform_relevant`, `platform_rationale`.
  - `write_digest(date_str: str, os_root: Path, synthesized: list[dict]) -> Path`.
  - `emit_proposals(synthesized: list[dict], os_root: Path) -> int` — returns count of proposals filed.
  - `run(os_root: Path) -> None` — top-level orchestration, called by `orion_ingest.sh`.

This task is integration glue over subprocess/filesystem side effects, which is why it isn't TDD'd function-by-function like Tasks 2-3 — instead, verify it via the dry-run in Step 4 below (this matches the spec's "Testing" section, which scopes unit tests to parser/filter/idempotency only).

- [ ] **Step 1: Implement bus send/poll**

Add to `orion_ingest.py`:

```python
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")


def send_fetch_request(msg: dict, os_root: Path) -> bool:
    fd, tmp_path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(msg, f)
        result = subprocess.run(
            [sys.executable, str(os_root / "system" / "scripts" / "bus.py"), "send", tmp_path],
            capture_output=True, text=True, timeout=30,
        )
        return result.returncode == 0 and result.stdout.startswith("SENT:")
    finally:
        os.unlink(tmp_path)


def poll_for_reply(thread_id: str, os_root: Path, timeout_s: int = 600, interval_s: int = 20) -> str | None:
    inbox = os_root / "system" / "bus" / "engineering.orion" / "inbox"
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if inbox.exists():
            for f in sorted(inbox.glob("*.json")):
                try:
                    reply = json.loads(f.read_text())
                except (json.JSONDecodeError, OSError):
                    continue
                if reply.get("thread") == thread_id:
                    return reply.get("body")
        time.sleep(interval_s)
    return None
```

- [ ] **Step 2: Implement synthesis, digest write, proposal emission, and `run()`**

```python
def synthesize_batch(items: list[dict], category_by_url: dict[str, str], hermes_bin: str) -> list[dict]:
    if not items:
        return []
    numbered = "\n".join(
        f"{i}. TITLE: {it['title']}\n   URL: {it['link']}\n   SNIPPET: {it['snippet']}"
        for i, it in enumerate(items, 1)
    )
    prompt = (
        "You are Orion, a technical news analyst for an AI/infra automation platform. "
        "For each numbered item below, return one JSON object with keys: "
        "\"index\" (int, matching the item number), \"takeaway\" (1-2 sentence executive "
        "synthesis of the technical content), \"integration_relevance\" (1-2 sentences on "
        "how this affects backend automated workflows or digital infrastructure), "
        "\"platform_relevant\" (bool: true only if this suggests a concrete upgrade this "
        "platform itself should adopt), \"platform_rationale\" (1 line, empty string if "
        "platform_relevant is false). Return ONLY a JSON array of these objects, no prose.\n\n"
        f"{numbered}"
    )
    result = subprocess.run(
        [hermes_bin, "chat", "-Q", "-q", prompt, "-m", "os-precision"],
        capture_output=True, text=True, timeout=300,
        env={**os.environ, "HERMES_HOME": "/opt/data"},
    )
    if result.returncode != 0 or not result.stdout.strip():
        return []
    try:
        parsed = json.loads(result.stdout.strip())
    except json.JSONDecodeError:
        return []

    enriched = []
    for entry in parsed:
        idx = entry.get("index")
        if not isinstance(idx, int) or not (1 <= idx <= len(items)):
            continue  # drop malformed item, keep the rest (spec: error handling)
        item = dict(items[idx - 1])
        item["category"] = category_by_url.get(item["source_url"], "Infrastructure")
        item["takeaway"] = entry.get("takeaway", "")
        item["integration_relevance"] = entry.get("integration_relevance", "")
        item["platform_relevant"] = bool(entry.get("platform_relevant", False))
        item["platform_rationale"] = entry.get("platform_rationale", "")
        enriched.append(item)
    return enriched[:40]  # scale_bound: max 40 digest items/day


def write_digest(date_str: str, os_root: Path, synthesized: list[dict]) -> Path:
    path = digest_path(date_str, os_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# Orion Daily Digest — {date_str}\n"]
    for it in synthesized:
        lines.append(f"## {it['title']}\n")
        lines.append(f"- **Source:** {it['link']}")
        lines.append(f"- **Category:** {it['category']}")
        lines.append(f"- **Core Technical Takeaway:** {it['takeaway']}")
        lines.append(f"- **Integration Relevance:** {it['integration_relevance']}\n")
    path.write_text("\n".join(lines))
    return path


def emit_proposals(synthesized: list[dict], os_root: Path) -> int:
    count = 0
    for it in synthesized:
        if not it.get("platform_relevant"):
            continue
        result = subprocess.run(
            [sys.executable, str(os_root / "system" / "scripts" / "bus.py"), "propose",
             "--from", "engineering.orion", "--project", "research_synthesis",
             "--subject", it["title"][:120], "--body", it.get("platform_rationale", "")],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            count += 1
    return count


def run(os_root: Path) -> None:
    import yaml

    date_str = datetime.now(_EDMONTON).strftime("%Y-%m-%d")
    if digest_exists(date_str, os_root):
        print(f"[orion] skip: digest already exists for {date_str}")
        return

    feeds_cfg = yaml.safe_load((os_root / "workspace" / "research_synthesis" / "intel" / "feeds.yaml").read_text())
    urls = [f["url"] for f in feeds_cfg["feeds"]]
    category_by_url = {f["url"]: f["category"] for f in feeds_cfg["feeds"]}
    keywords = feeds_cfg["keywords"]

    msg_id = f"orion-fetch-{int(time.time())}"
    ts = datetime.now(_EDMONTON).isoformat()
    msg = build_fetch_message(urls, msg_id, ts)

    if not send_fetch_request(msg, os_root):
        print("[orion] skip: fetch request send failed")
        return

    reply_body = poll_for_reply(msg_id, os_root)
    if not reply_body:
        print("[orion] skip: no reply from Ren within timeout")
        return

    items = parse_reply(reply_body)
    filtered = filter_by_keywords(items, keywords)
    if not filtered:
        print("[orion] skip: no items matched keyword filter")
        return

    synthesized = synthesize_batch(filtered, category_by_url, os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes"))
    if not synthesized:
        print("[orion] skip: synthesis failed or returned nothing")
        return

    path = write_digest(date_str, os_root, synthesized)
    n_proposals = emit_proposals(synthesized, os_root)
    print(f"[orion] wrote {path} ({len(synthesized)} items, {n_proposals} proposals filed)")


if __name__ == "__main__":
    run(Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")))
```

- [ ] **Step 3: Run the existing test suite to confirm nothing broke**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: same 5 `OK:` lines as Task 3 (this task adds no new pure-function tests — see task rationale above).

- [ ] **Step 4: Dry-run against the real bus (manual verification, not part of the automated suite)**

Run:
```bash
python3 -c "
from pathlib import Path
import sys
sys.path.insert(0, 'workspace/scripts')
from orion_ingest import run
run(Path('/opt/data/agentic-os-root'))
"
```
Expected: either `[orion] wrote data/research/orion/<today>.md (...)` with a real digest file created, or a `[orion] skip: ...` line explaining why (e.g. Ren's daemon isn't running, Firecrawl quota exhausted) — both are acceptable outcomes for a dry run; a Python traceback is not. If it skips, confirm the reason against Ren's log (`system/logs/network_coordinator.log`) before treating the task as done.

- [ ] **Step 5: Commit**

```bash
git add workspace/scripts/orion_ingest.py
git commit -m "feat(orion): add bus send/poll, hermes synthesis, digest writer, proposal emission"
```

---

### Task 5: Cron wrapper, sync registration, end-to-end verification

**Files:**
- Create: `workspace/scripts/orion_ingest.sh`
- Modify: none (registration already done in Task 1; this task runs the sync and verifies it)

**Interfaces:**
- Consumes: `orion_ingest.py`'s `run()` (Task 4), `PROJECT.yaml` entry (Task 1).
- Produces: nothing new for later tasks — this is the terminal task.

- [ ] **Step 1: Write `orion_ingest.sh`**

```bash
#!/usr/bin/env bash
# orion_ingest.sh — daily cron entrypoint for Orion (engineering.orion).
# Ingests configured RSS feeds via Ren's relay, filters, synthesizes, writes
# the daily digest, and files self-improvement proposals. See:
#   docs/superpowers/specs/2026-08-17-orion-agent-design.md
set -euo pipefail

OS_ROOT="${OS_ROOT:-/opt/data/agentic-os-root}"
source "$OS_ROOT/system/scripts/lib/common.sh"

with_lock "orion_ingest"   # holds fd 9 for the rest of this process; flock released on exit
python3 "$OS_ROOT/workspace/scripts/orion_ingest.py"
```

(`with_lock` takes just a lock name — it opens the lockfile on fd 9 and `flock -n`s the *current shell*, exiting 0 if another instance already holds it. It does not wrap a command, so the actual work is the plain `python3` call on the next line. `orion_ingest.py`'s `__main__` block from Task 4 already calls `run()` directly when invoked as a script.)

- [ ] **Step 2: Make it executable**

```bash
chmod +x workspace/scripts/orion_ingest.sh
```

- [ ] **Step 3: Run `sync_workspace.py` and verify registration**

```bash
python3 system/scripts/sync_workspace.py
python3 -c "
import json
m = json.load(open('system/manifest.json'))
agents = m.get('agents', [])
ids = [a.get('id') if isinstance(a.get('id'), str) else a.get('agent_id') for a in agents] if isinstance(agents, list) else list(agents.keys())
assert 'engineering.orion' in ids, 'engineering.orion not registered in manifest'
print('OK: engineering.orion registered')
"
ls department/engineering/engineering.orion.yaml
```
Expected: `OK: engineering.orion registered` and the generated yaml file exists.

- [ ] **Step 4: Run the architecture audit for this project**

```bash
python3 system/scripts/architecture_audit.py --project research_synthesis
```
Expected: no new gaps for `engineering.orion` (idempotency_key, recovery_behavior, scale_bound, learnings-file-exists all satisfied per Task 1's registration).

- [ ] **Step 5: Run the full test suite one more time**

Run: `python3 workspace/scripts/test_orion_ingest.py`
Expected: 5 `OK:` lines.

- [ ] **Step 6: Commit**

```bash
git add workspace/scripts/orion_ingest.sh
git commit -m "feat(orion): add cron wrapper, complete registration"
```

- [ ] **Step 7: Run `gen_org.py --check` to confirm ORG.md doesn't drift silently**

```bash
python3 system/scripts/gen_org.py --check
```
Expected: passes, or reports a diff — if it reports a diff, regenerate per the script's own instructions (this is a generated file per repo convention; do not hand-edit ORG.md).
