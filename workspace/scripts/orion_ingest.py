#!/usr/bin/env python3
"""orion_ingest.py — core logic for the Orion news-intel agent.

Fetches nothing directly: every network access is a bus message to Ren
(devops.network_coordinator). This module holds the pure parsing/filtering
logic plus the bus/Hermes orchestration built up over Tasks 2-4.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_EDMONTON = ZoneInfo("America/Edmonton")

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


def distribute_across_categories(
    items: list[dict], category_by_url: dict[str, str], cap: int
) -> list[dict]:
    """Round-robin items across their source category so one prolific
    category (e.g. Infrastructure vendor blogs matching every keyword)
    can't fill the whole cap before other categories get a turn. Order
    within each category is preserved; categories rotate in first-seen
    order."""
    buckets: dict[str, list[dict]] = {}
    for item in items:
        cat = category_by_url.get(item["source_url"], "Infrastructure")
        buckets.setdefault(cat, []).append(item)

    cat_order = list(buckets.keys())
    result = []
    while len(result) < cap and any(buckets[c] for c in cat_order):
        for cat in cat_order:
            if not buckets[cat]:
                continue
            result.append(buckets[cat].pop(0))
            if len(result) >= cap:
                break
    return result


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


def send_fetch_request(msg: dict, os_root: Path) -> bool:
    fd, tmp_path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(msg, f)
        try:
            result = subprocess.run(
                [sys.executable, str(os_root / "system" / "scripts" / "bus.py"), "send", tmp_path],
                capture_output=True, text=True, timeout=30,
            )
        except (subprocess.TimeoutExpired, OSError):
            return False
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

    result = None
    for attempt in range(3):  # spec: 3 attempts, mirrors hermes_call_with_retry
        try:
            result = subprocess.run(
                [hermes_bin, "chat", "-Q", "-q", prompt, "-m", "os-precision"],
                capture_output=True, text=True, timeout=300,
                env={**os.environ, "HERMES_HOME": "/opt/data"},
            )
        except (subprocess.TimeoutExpired, OSError):
            result = None
        if result is not None and result.returncode == 0 and result.stdout.strip():
            break
        if attempt < 2:
            time.sleep(2)
    if result is None or result.returncode != 0 or not result.stdout.strip():
        return []
    try:
        parsed = json.loads(result.stdout.strip())
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []

    enriched = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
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
    return enriched[:40]  # defensive no-op; primary cap now applied at filtration in run()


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
        try:
            result = subprocess.run(
                [sys.executable, str(os_root / "system" / "scripts" / "bus.py"), "propose",
                 "--from", "engineering.orion", "--project", "research_synthesis",
                 "--subject", it["title"][:120], "--body", it.get("platform_rationale", "")],
                capture_output=True, text=True, timeout=30,
            )
        except (subprocess.TimeoutExpired, OSError):
            continue
        if result.returncode == 0:
            count += 1
    return count


def log_outcome(os_root: Path, outcome: str, detail: str = "") -> None:
    """Append a structured, timestamped line to system/logs/engineering.orion.log."""
    log_path = Path(os_root) / "system" / "logs" / "engineering.orion.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(_EDMONTON).isoformat()
    with log_path.open("a") as f:
        f.write(f"[{ts}] outcome={outcome} detail={detail}\n")


# Ren caps a single SCRAPE_URLS message at 5 URLs (daemon.py MAX_SCRAPE_URLS).
_REN_MAX_URLS_PER_MSG = 5


def _fetch_urls(urls: list[str], os_root: Path) -> str:
    """Send one fetch request for <= _REN_MAX_URLS_PER_MSG URLs and return the
    reply body, or "" if the send/poll failed."""
    msg_id = f"orion-fetch-{int(time.time() * 1000)}"
    ts = datetime.now(_EDMONTON).isoformat()
    msg = build_fetch_message(urls, msg_id, ts)
    if not send_fetch_request(msg, os_root):
        return ""
    return poll_for_reply(msg_id, os_root) or ""


def run(os_root: Path) -> None:
    import yaml

    date_str = datetime.now(_EDMONTON).strftime("%Y-%m-%d")
    if digest_exists(date_str, os_root):
        print(f"[orion] skip: digest already exists for {date_str}")
        log_outcome(os_root, "skip", f"digest already exists for {date_str}")
        return

    feeds_cfg = yaml.safe_load((os_root / "workspace" / "research_synthesis" / "intel" / "feeds.yaml").read_text())
    urls = [f["url"] for f in feeds_cfg["feeds"]]
    category_by_url = {f["url"]: f["category"] for f in feeds_cfg["feeds"]}
    keywords = feeds_cfg["keywords"]

    # Ren drops anything past the first 5 URLs in a message, so split into
    # batches and merge the reply bodies before parsing.
    batches = [urls[i:i + _REN_MAX_URLS_PER_MSG] for i in range(0, len(urls), _REN_MAX_URLS_PER_MSG)]
    combined_body = ""
    any_batch_ok = False
    for batch in batches:
        body = _fetch_urls(batch, os_root)
        if body:
            if combined_body:
                combined_body += "\n\n" + body
            else:
                combined_body = body
            any_batch_ok = True

    if not any_batch_ok:
        print("[orion] skip: no reply from Ren within timeout")
        log_outcome(os_root, "skip", "no reply from Ren within timeout (all batches failed)")
        return

    items = parse_reply(combined_body)
    filtered = filter_by_keywords(items, keywords)
    # scale_bound: max 40 digest items/day, round-robined across categories
    # so a prolific category (e.g. Infrastructure vendor blogs, which match
    # keywords like "inference"/"scaling"/"compute" far more often) can't
    # crowd out other categories before the cap is reached.
    filtered = distribute_across_categories(filtered, category_by_url, cap=40)
    if not filtered:
        print("[orion] skip: no items matched keyword filter")
        log_outcome(os_root, "skip", "no items matched keyword filter")
        return

    synthesized = synthesize_batch(filtered, category_by_url, os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes"))
    if not synthesized:
        print("[orion] skip: synthesis failed or returned nothing")
        log_outcome(os_root, "skip", "synthesis failed or returned nothing")
        return

    path = write_digest(date_str, os_root, synthesized)
    n_proposals = emit_proposals(synthesized, os_root)
    print(f"[orion] wrote {path} ({len(synthesized)} items, {n_proposals} proposals filed)")
    log_outcome(os_root, "digest_written", f"path={path} items={len(synthesized)} proposals={n_proposals}")


if __name__ == "__main__":
    run(Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")))
