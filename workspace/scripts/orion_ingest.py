#!/usr/bin/env python3
"""orion_ingest.py — core logic for the Orion news-intel agent.

Fetches nothing directly: every network access is a bus message to Ren
(devops.network_coordinator). This module holds the pure parsing/filtering
logic plus the bus/Hermes orchestration built up over Tasks 2-4.
"""

import re
from pathlib import Path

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


if __name__ == "__main__":
    pass
