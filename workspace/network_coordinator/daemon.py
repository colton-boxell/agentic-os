#!/usr/bin/env python3
"""
Ren (Network Coordinator) — Daemon Mode

Runs continuously, polling the bus inbox for network requests. Queues, rate-limits,
fragments by MTU, and relays to external APIs with exponential backoff. Replies
land in originating agent's inbox.

Startup: systemctl start network-coordinator
Status:  systemctl status network-coordinator
Logs:    tail -f /opt/data/agentic-os-root/system/logs/network_coordinator.log

Environment variables (required):
    OPENROUTER_API_KEY  — Bearer token for OpenRouter
    OS_ROOT             — Agentic OS root (default: /opt/data/agentic-os-root)
"""

import asyncio
import html
import ipaddress
import json
import logging
import logging.handlers
import os
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error
import urllib.parse
import defusedxml.ElementTree as ET  # RSS/Atom feeds are external input — stdlib ET is XXE-vulnerable
from datetime import datetime
from pathlib import Path
from threading import Event
from zoneinfo import ZoneInfo

EDMONTON = ZoneInfo("America/Edmonton")

# ─────────────────────────────────────────────────────────────────────────────
# Constants & Setup
# ─────────────────────────────────────────────────────────────────────────────

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
BUS_DIR = OS_ROOT / "system" / "bus"
LOGS_DIR = OS_ROOT / "system" / "logs"
EVENTS_JSONL_PATH = OS_ROOT / "system" / "logs" / "events.jsonl"
STATE_PATH = OS_ROOT / "workspace" / "network_coordinator" / "state.json"

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Firecrawl — real web access. When set, research requests are answered from
# fetched pages (search -> scrape -> synthesize with citations) instead of
# model memory alone.
FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
FIRECRAWL_SEARCH_URL = "https://api.firecrawl.dev/v1/search"
FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v1/scrape"
# DuckDuckGo lite search — free, no API key, no credits. Primary search lane;
# Firecrawl is the paid fallback for when DDG is stonewalled (rate-limited/blocked).
# The html.duckduckgo.com endpoint serves a bot-detection captcha to non-browser
# UAs from this host; lite.duckduckgo.com/lite/ does not (verified empirically).
DDG_HTML_URL = "https://lite.duckduckgo.com/lite/"
MAX_SEARCH_QUERIES = 3
RESULTS_PER_QUERY = 3
MAX_SOURCES = 8
CHARS_PER_SOURCE = 4000
# Deterministic-fetch lane (SEARCH_QUERIES:/SCRAPE_URLS: body headers)
MAX_SCRAPE_URLS = 5
CHARS_PER_SCRAPE = 6000
# NOTE: default must be a general-purpose model — content-safety classifiers
# return verdicts like "User Safety: safe" instead of research output.
MODEL = os.environ.get("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")

# Rate limiting
DAILY_LIMIT = 1000
RATE_LIMIT_PER_MIN = 20
MIN_INTERVAL_SECS = 60.0 / RATE_LIMIT_PER_MIN

# Loop pacing — sleep EVERY iteration; back off when messages fail/defer,
# otherwise a single stuck inbox message spins the loop at full CPU and
# floods the log (observed: ~570MB in 6 minutes on 2026-07-10).
POLL_INTERVAL_SECS = 5
ERROR_BACKOFF_SECS = 60

# MTU chunking
AGENTIC_MTU = 500
CHARS_PER_TOKEN = 4
CHUNK_CHARS = AGENTIC_MTU * CHARS_PER_TOKEN

LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [network_coordinator] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    handlers=[
        logging.handlers.RotatingFileHandler(
            LOGS_DIR / "network_coordinator.log",
            maxBytes=10 * 1024 * 1024, backupCount=3,
        ),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("network_coordinator")

# Graceful shutdown
shutdown_event = Event()


def signal_handler(sig, frame):
    log.info("SIGTERM received; shutting down gracefully")
    shutdown_event.set()


signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)


# ─────────────────────────────────────────────────────────────────────────────
# Queue & Rate Limiting
# ─────────────────────────────────────────────────────────────────────────────


class RateLimiter:
    def __init__(self):
        self.last_request_time = 0
        self.daily_quota = DAILY_LIMIT
        self.requests_today = 0
        self.last_reset_date = datetime.now(EDMONTON).date()
        self._restore_quota()

    def _today(self):
        """Return current date in Edmonton timezone."""
        return datetime.now(EDMONTON).date()

    def _restore_quota(self):
        """Restore daily count from state.json if the date matches today."""
        try:
            if STATE_PATH.exists():
                data = json.loads(STATE_PATH.read_text())
                quota = data.get("_quota", {})
                stored_date = quota.get("daily_date", "")
                stored_count = quota.get("daily_count", 0)
                today_str = self._today().isoformat()
                if stored_date == today_str:
                    self.requests_today = stored_count
                    self.last_reset_date = self._today()
                    log.info(
                        f"Restoring quota from state.json: {self.requests_today}/{DAILY_LIMIT} "
                        f"requests used today ({today_str})"
                    )
                else:
                    log.info(
                        f"state.json quota date {stored_date!r} != today {today_str!r}; "
                        "starting fresh count"
                    )
        except Exception as e:
            log.warning(f"Could not restore quota from state.json: {e}")

    def _persist_quota(self):
        """Atomically write the _quota key back to state.json, preserving other keys."""
        try:
            data = {}
            if STATE_PATH.exists():
                try:
                    data = json.loads(STATE_PATH.read_text())
                except Exception:
                    pass  # Corrupt file — overwrite below
            data["_quota"] = {
                "daily_count": self.requests_today,
                "daily_date": self._today().isoformat(),
            }
            tmp = STATE_PATH.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2))
            os.replace(tmp, STATE_PATH)
        except Exception as e:
            log.warning(f"Could not persist quota to state.json: {e}")

    def check_quota(self):
        """Check if we have quota remaining today."""
        today = self._today()
        if today != self.last_reset_date:
            self.requests_today = 0
            self.last_reset_date = today
            log.info(f"Daily quota reset for {today}: {self.requests_today}/{DAILY_LIMIT}")

        return self.requests_today < self.daily_quota

    def wait_rate_limit(self):
        """Enforce per-minute rate limit."""
        elapsed = time.time() - self.last_request_time
        if elapsed < MIN_INTERVAL_SECS:
            wait_time = MIN_INTERVAL_SECS - elapsed
            log.debug(f"Rate limit: sleeping {wait_time:.2f}s")
            time.sleep(wait_time)

    def record_request(self):
        """Record a successful API request and persist the count."""
        self.last_request_time = time.time()
        self.requests_today += 1
        self._persist_quota()


# ─────────────────────────────────────────────────────────────────────────────
# Bus Operations
# ─────────────────────────────────────────────────────────────────────────────


def find_inbox_messages():
    """Find all pending messages in network_coordinator inbox."""
    inbox = BUS_DIR / "devops.network_coordinator" / "inbox"
    if not inbox.exists():
        return []
    return sorted(inbox.glob("*.json"))


def read_message(msg_path: Path) -> dict:
    """Read and parse a bus message."""
    try:
        return json.loads(msg_path.read_text())
    except Exception as e:
        log.error(f"Failed to read message {msg_path.name}: {e}")
        return None


def send_reply(originator_id: str, request_msg: dict, response_body: str, run_id: str = ""):
    """Send a reply back to the originating agent."""
    reply = {
        "id": f"re-{request_msg['id']}-{int(time.time())}",
        "from": "devops.network_coordinator",
        "to": originator_id,
        "subject": f"Re: {request_msg.get('subject', 'Request')}",
        "body": response_body,
        "thread": request_msg.get("id"),
        "type": "memo",
        "ts": datetime.now(EDMONTON).isoformat(),
    }
    if run_id:
        reply["run_id"] = run_id

    # Write to originating agent's inbox
    agent_inbox = BUS_DIR / originator_id / "inbox"
    agent_inbox.mkdir(parents=True, exist_ok=True)
    reply_path = agent_inbox / f"{reply['id']}.json"
    reply_path.write_text(json.dumps(reply, indent=2))
    log.info(f"Reply sent to {originator_id}: {reply['id']} run_id={run_id or '-'!r}")


def move_to_processed(msg_path: Path):
    """Move message from inbox to processed."""
    processed = msg_path.parent.parent / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    msg_path.rename(processed / msg_path.name)


# ─────────────────────────────────────────────────────────────────────────────
# API Calls
# ─────────────────────────────────────────────────────────────────────────────


def call_external_api(prompt: str) -> str:
    """Make an HTTP request to OpenRouter."""
    if not API_KEY:
        return None

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        req = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            if result.get("choices"):
                return result["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        if e.code == 403:
            log.error("OpenRouter 403: quota exceeded or invalid key")
        else:
            log.error(f"OpenRouter HTTP {e.code}: {e.reason}")
    except Exception as e:
        log.error(f"API call failed: {e}")

    return None


def llm(prompt: str, rate_limiter: RateLimiter) -> str:
    """Rate-limited model call. Returns None on failure."""
    rate_limiter.wait_rate_limit()
    result = call_external_api(prompt)
    if result:
        rate_limiter.record_request()
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Web Research (Firecrawl)
# ─────────────────────────────────────────────────────────────────────────────


def duckduckgo_search(query: str, limit: int = RESULTS_PER_QUERY) -> list:
    """Free web search via DuckDuckGo's HTML endpoint — no API key, no credits.

    Returns [{url, title}] (no content; caller scrapes separately). Empty
    list means stonewalled (blocked/rate-limited) or no results — caller
    falls back to Firecrawl."""
    req = urllib.request.Request(
        f"{DDG_HTML_URL}?{urllib.parse.urlencode({'q': query})}",
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
            )
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        log.warning(f"DuckDuckGo search failed for '{query[:60]}': {e}")
        return []
    results = []
    for m in re.finditer(r'''<a[^>]+href=["']([^"']+)["'][^>]*class=["']result-link["'][^>]*>(.*?)</a>''', body, re.S):
        url, title_html = m.groups()
        url = html.unescape(url)
        # DDG wraps result links in a redirect: //duckduckgo.com/l/?uddg=<encoded>
        parsed = urllib.parse.urlparse(url)
        if parsed.path == "/l/":
            url = urllib.parse.parse_qs(parsed.query).get("uddg", [url])[0]
        title = html.unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
        if url.startswith("http"):
            results.append({"url": url, "title": title})
        if len(results) >= limit:
            break
    if not results:
        log.warning(f"DuckDuckGo search stonewalled/empty for '{query[:60]}'")
    return results


def web_search(query: str, limit: int = RESULTS_PER_QUERY) -> list:
    """Search the web and return [{url, title, markdown}] with page content.

    DuckDuckGo + local Crawl4AI scraping is the free primary lane. Falls back
    to Firecrawl (paid credits) only when DDG is stonewalled or none of its
    results scrape locally."""
    sources = []
    for r in duckduckgo_search(query, limit):
        markdown = crawl4ai_scrape(r["url"])
        if markdown:
            sources.append({"url": r["url"], "title": r["title"], "markdown": markdown})
    if sources:
        return sources
    return firecrawl_search(query, limit)


def firecrawl_search(query: str, limit: int = RESULTS_PER_QUERY) -> list:
    """Search the web and return [{url, title, markdown}] with page content."""
    payload = {
        "query": query,
        "limit": limit,
        "scrapeOptions": {"formats": ["markdown"]},
    }
    req = urllib.request.Request(
        FIRECRAWL_SEARCH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            result = json.loads(resp.read())
        if not result.get("success"):
            log.warning(f"Firecrawl search unsuccessful for '{query[:60]}'")
            return []
        return [
            {
                "url": d.get("url", ""),
                "title": d.get("title", ""),
                "markdown": (d.get("markdown") or d.get("description") or ""),
            }
            for d in result.get("data", [])
            if d.get("url")
        ]
    except Exception as e:
        log.warning(f"Firecrawl search failed for '{query[:60]}': {e}")
        return []


def _resolves_to_public_address(hostname: str) -> bool:
    """Reject hostnames that resolve to loopback/private/link-local/reserved
    addresses (incl. the 169.254.169.254 cloud metadata endpoint) — crwl runs a
    real browser locally, so an internal URL here is SSRF against this host."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False
    for info in infos:
        addr = info[4][0]
        ip = ipaddress.ip_address(addr.split("%")[0])
        if (
            ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_reserved or ip.is_multicast or ip.is_unspecified
        ):
            return False
    return True


def crawl4ai_scrape(url: str) -> str:
    """Local fallback scrape when Firecrawl fails (exhausted credits, bad key,
    API outage). Runs Crawl4AI's CLI against the shared Playwright Chromium —
    no API key, no credits, no external service. Returns '' on failure."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        log.warning(f"crawl4ai fallback refused non-http(s) url: {url!r}")
        return ""
    if parsed.username or parsed.password:
        log.warning(f"crawl4ai fallback refused url with userinfo: {url!r}")
        return ""
    if not _resolves_to_public_address(parsed.hostname):
        log.warning(f"crawl4ai fallback refused non-public host: {url!r}")
        return ""
    # ponytail: checks the initial host only, crwl follows redirects and a
    # malicious page could 302 to an internal address post-check. Upgrade if
    # deterministic_fetch URLs ever stop being trusted-agent-only (verdict
    # token gate, same as _execute_external_action).
    try:
        res = subprocess.run(
            ["crwl", "crawl", "-o", "markdown", "--", url],
            capture_output=True, text=True, timeout=90,
        )
        if res.returncode != 0:
            log.warning(f"crawl4ai fallback failed for {url}: {res.stderr.strip()[:200]}")
            return ""
        return res.stdout.strip()
    except Exception as e:
        log.warning(f"crawl4ai fallback failed for {url}: {e}")
        return ""


_ATOM_NS = "{http://www.w3.org/2005/Atom}"


def _strip_html(text: str) -> str:
    """Feed descriptions/summaries are frequently HTML fragments — strip tags
    so the markdown block Ren returns doesn't carry raw <p>/<a> noise."""
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def raw_feed_fetch(url: str) -> str:
    """Fetch a URL as raw RSS/Atom XML and render items as markdown links.

    Firecrawl's markdown converter targets HTML anchors, not feed XML
    <item>/<entry> structure, so scraping an RSS URL through it silently
    drops every link (confirmed empirically: 6/8 Orion feeds returned 0
    markdown links on first real run). This parses the feed directly with
    stdlib ElementTree and emits the same "[title](link)\\nsnippet" shape
    callers already parse — no downstream change needed. Returns '' if the
    URL isn't well-formed RSS/Atom (caller falls back to firecrawl_scrape).
    """
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return ""
    if parsed.username or parsed.password:
        return ""
    if not _resolves_to_public_address(parsed.hostname):
        log.warning(f"raw_feed_fetch refused non-public host: {url!r}")
        return ""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; AgenticOS-Orion/1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
    except Exception:
        return ""
    try:
        root = ET.fromstring(body)
    except Exception:
        # ET.ParseError (malformed XML) or defusedxml's EntitiesForbidden /
        # ExternalReferenceForbidden (malicious feed) — either way, not a
        # feed we can trust; fall back to firecrawl_scrape.
        return ""

    lines = []
    # RSS 2.0: <rss><channel><item><title>/<link>/<description>
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        if title and link:
            lines.append(f"[{title}]({link})\n{desc[:300]}")
    # Atom: <feed><entry><title>/<link href=.../<summary>
    if not lines:
        for entry in root.findall(f"./{_ATOM_NS}entry"):
            title = (entry.findtext(f"{_ATOM_NS}title") or "").strip()
            link_el = entry.find(f"{_ATOM_NS}link")
            link = link_el.get("href", "") if link_el is not None else ""
            summary = _strip_html(entry.findtext(f"{_ATOM_NS}summary") or entry.findtext(f"{_ATOM_NS}content") or "")
            if title and link:
                lines.append(f"[{title}]({link})\n{summary[:300]}")
    return "\n\n".join(lines)


def firecrawl_scrape(url: str) -> str:
    """Scrape a single URL, return its markdown ('' on failure).

    Firecrawl is primary (handles anti-bot/JS-heavy sites better). Any
    failure — exhausted team credits, bad key, API outage — falls back to
    a local Crawl4AI crawl so a Firecrawl account issue doesn't silently
    drop sources from deterministic_fetch.
    """
    payload = {"url": url, "formats": ["markdown"], "onlyMainContent": True}
    req = urllib.request.Request(
        FIRECRAWL_SCRAPE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            result = json.loads(resp.read())
        if not result.get("success"):
            log.warning(f"Firecrawl scrape unsuccessful for {url} — falling back to crawl4ai")
            return crawl4ai_scrape(url)
        return (result.get("data") or {}).get("markdown") or crawl4ai_scrape(url)
    except Exception as e:
        log.warning(f"Firecrawl scrape failed for {url}: {e} — falling back to crawl4ai")
        return crawl4ai_scrape(url)


def _append_events_jsonl(run_id: str, agent: str, op: str, outcome: str, detail: str = "") -> None:
    """Append one events.jsonl-shaped line, matching common.sh's emit_event shape
    (Phase 1). Never called when run_id is empty — an unattributed event is not
    written; never fabricate a run attribution."""
    if not run_id:
        return
    line = json.dumps({
        "ts": datetime.now(EDMONTON).isoformat(),
        "run_id": run_id,
        "agent": agent,
        "op": op,
        "outcome": outcome,
        "detail": detail,
        # ponytail: Ren serves many concurrent requests, not a single run, so no
        # per-run sequence counter applies here — the bridge orders by ts/arrival,
        # not seq (confirmed in Phase 1's final review), so seq=0 is safe.
        "seq": 0,
    })
    EVENTS_JSONL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EVENTS_JSONL_PATH.open("a") as f:
        f.write(line + "\n")


def deterministic_fetch(request_body: str, run_id: str = "", msg_id: str = "", agent: str = "") -> str:
    """Deterministic lane: the requester pins exact queries/URLs; no LLM anywhere.

    Body convention (either or both sections, one item per line):
        SEARCH_QUERIES:
        site:reddit.com/r/Edmonton EV charger
        SCRAPE_URLS:
        https://www.kijiji.ca/b-edmonton/ev-charger/k0l1700203

    Returns per-source markdown blocks with URLs, or None if nothing fetched
    (caller replies FETCH_FAILED — never a model-only fallback, which would
    hallucinate sources)."""
    queries, urls, section = [], [], None
    for line in request_body.splitlines():
        line = line.strip()
        if line == "SEARCH_QUERIES:":
            section = queries
        elif line == "SCRAPE_URLS:":
            section = urls
        elif not line:
            section = None
        elif section is not None:
            section.append(line)
    urls = [u for u in urls if u.startswith("https://") or u.startswith("http://")]

    rid = run_id or "-"
    blocks = []
    for query in queries[:MAX_SEARCH_QUERIES]:
        results = web_search(query)
        n_with_content = sum(1 for src in results if src["markdown"])
        outcome = "ok" if n_with_content else "empty"
        log.info(
            f"fetch run_id={rid!r} msg_id={msg_id or '-'!r} op=search "
            f"outcome={outcome} "
            f"query={query[:80]!r} results={n_with_content}"
        )
        _append_events_jsonl(run_id, agent, "fetch", outcome, f"op=search query={query[:80]!r} results={n_with_content}")
        for src in results:
            if src["markdown"]:
                blocks.append(f"=== {src['url']} ===\n{src['markdown'][:CHARS_PER_SOURCE]}")
    for url in urls[:MAX_SCRAPE_URLS]:
        markdown = raw_feed_fetch(url)
        op = "scrape_feed" if markdown else "scrape"
        if not markdown:
            markdown = firecrawl_scrape(url)
        outcome = "ok" if markdown else "empty"
        log.info(
            f"fetch run_id={rid!r} msg_id={msg_id or '-'!r} op={op} "
            f"outcome={outcome} url={url}"
        )
        _append_events_jsonl(run_id, agent, "fetch", outcome, f"op={op} url={url}")
        if markdown:
            blocks.append(f"=== {url} ===\n{markdown[:CHARS_PER_SCRAPE]}")
    if not blocks:
        return None
    log.info(f"Deterministic fetch: {len(queries)} queries + {len(urls)} urls -> {len(blocks)} blocks")
    return "\n\n".join(blocks)


def web_research(request_body: str, rate_limiter: RateLimiter) -> str:
    """Answer a research request from fetched web pages with real citations.

    Returns None if no sources could be gathered (caller falls back to
    model-only with a disclosure header)."""
    # Step 1: derive search queries from the request
    query_prompt = (
        "Turn this research request into web search queries. "
        f"Return ONLY the queries, one per line, at most {MAX_SEARCH_QUERIES}, "
        "no numbering.\n\nRequest:\n" + request_body[:CHUNK_CHARS]
    )
    raw_queries = llm(query_prompt, rate_limiter)
    if not raw_queries:
        return None
    queries = [q.strip() for q in raw_queries.splitlines() if q.strip()][:MAX_SEARCH_QUERIES]

    # Step 2: search + fetch, dedupe by URL
    sources = []
    seen = set()
    for query in queries:
        for src in web_search(query):
            if src["url"] not in seen and src["markdown"]:
                seen.add(src["url"])
                sources.append(src)
            if len(sources) >= MAX_SOURCES:
                break
        if len(sources) >= MAX_SOURCES:
            break

    if not sources:
        return None
    log.info(f"Web research: {len(queries)} queries -> {len(sources)} sources")

    # Step 3: synthesize from fetched content with real citations
    source_block = "\n\n".join(
        f"[{i}] {s['url']}\nTitle: {s['title']}\n{s['markdown'][:CHARS_PER_SOURCE]}"
        for i, s in enumerate(sources, 1)
    )
    synthesis_prompt = (
        "Answer the research request below using ONLY the fetched web sources. "
        "Cite sources inline by URL. If the sources do not cover part of the "
        "request, say so explicitly rather than inventing an answer.\n\n"
        f"Request:\n{request_body[:CHUNK_CHARS]}\n\nSources:\n{source_block}"
    )
    synthesis = llm(synthesis_prompt, rate_limiter)
    if not synthesis:
        return None

    # Append the source list deterministically — models cite "[1]" labels;
    # downstream agents need the actual URLs for evidence grounding.
    source_list = "\n".join(f"[{i}] {s['url']}" for i, s in enumerate(sources, 1))
    return f"{synthesis}\n\nSources:\n{source_list}"


# ─────────────────────────────────────────────────────────────────────────────
# SecOps External-Action Enforcement (WP6)
# ─────────────────────────────────────────────────────────────────────────────

_VERDICTS_DIR = OS_ROOT / "system" / "bus" / "secops" / "verdicts"


def _secops_log(action: str, outcome: str, detail: str = "") -> None:
    """Structured log line to secops.log, same format as bus.log."""
    secops_log = OS_ROOT / "system" / "logs" / "secops.log"
    secops_log.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(EDMONTON).isoformat()
    line = f"{ts}\tagent=ren\taction={action}\toutcome={outcome}"
    if detail:
        line += f"\tdetail={detail}"
    with secops_log.open("a") as f:
        f.write(line + "\n")


def _consume_token(req_id: str, payload_digest: str) -> tuple[bool, str]:
    """
    Atomically verify and consume a SecOps verdict token.
    Returns (ok, reason). 'ok' is True only if all checks pass and the token
    is now marked consumed. Double-spend is prevented by atomic rename.

    Checks (in order):
      1. Token file exists
      2. decision == 'approved'
      3. consumed == False
      4. expires_ts has not passed
      5. payload_digest matches token's payload_digest
    """
    import hashlib as _hashlib
    token_path = _VERDICTS_DIR / f"{req_id}.token.json"

    if not token_path.exists():
        return False, f"no verdict token for req_id={req_id!r}"

    try:
        token = json.loads(token_path.read_text())
    except Exception as e:
        return False, f"token parse error: {e}"

    if token.get("decision") != "approved":
        return False, f"token decision is {token.get('decision')!r}, not 'approved'"

    if token.get("consumed"):
        return False, "token already consumed (replay attempt)"

    expires_str = token.get("expires_ts", "")
    try:
        from datetime import datetime as _dt
        from zoneinfo import ZoneInfo as _ZI
        expires = _dt.fromisoformat(expires_str)
        if _dt.now(_ZI("America/Edmonton")) > expires:
            return False, f"token expired at {expires_str}"
    except Exception as e:
        return False, f"could not parse expires_ts {expires_str!r}: {e}"

    if token.get("payload_digest") != payload_digest:
        return False, (
            f"payload_digest mismatch: token has {token.get('payload_digest','?')[:20]}... "
            f"action has {payload_digest[:20]}..."
        )

    # Mark consumed atomically: write new version to .consuming temp, then rename over token
    consumed_token = {**token, "consumed": True, "consumed_ts": datetime.now(EDMONTON).isoformat()}
    tmp_path = token_path.with_suffix(".consuming")
    try:
        tmp_path.write_text(json.dumps(consumed_token, indent=2))
        os.replace(tmp_path, token_path)
    except Exception as e:
        tmp_path.unlink(missing_ok=True)
        return False, f"failed to mark token consumed: {e}"

    return True, "token verified and consumed"


def _sha256_file_ren(path: Path) -> str:
    import hashlib as _hashlib
    h = _hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def _execute_external_action(msg: dict, action: dict, from_agent: str, msg_id: str) -> bool:
    """
    Execute an approved external action via HTTP.
    Returns True if the action was dispatched (or refused with a reply sent).
    Token is consumed before execution; any check failure sends a denial memo.

    The calling agent must supply 'verdict_token: <req_id>' in the message body
    (as plain text or JSON key). Falls back to the thread field, then msg_id.
    """
    # Extract verdict_token from body (JSON or plain "verdict_token: <id>")
    body_raw = msg.get("body", "")
    req_id = None
    try:
        body_obj = json.loads(body_raw)
        req_id = body_obj.get("verdict_token")
    except (json.JSONDecodeError, AttributeError):
        # Plain text: "verdict_token: req-001" on any line
        for line in body_raw.splitlines():
            if line.startswith("verdict_token:"):
                req_id = line.split(":", 1)[1].strip()
                break
    if not req_id:
        req_id = msg.get("thread") or msg_id
    payload_digest = action.get("payload_digest", "")
    payload_path_rel = action.get("payload_path", "")
    target_url = action.get("target_url", "")
    action_class = action.get("class", "other")
    platform = action.get("platform", "")

    def _deny(reason: str) -> bool:
        _secops_log("secops_enforcement", "denied",
                    f"req_id={req_id} reason={reason[:200]}")
        log.warning(f"SecOps enforcement denied {req_id}: {reason}")
        send_reply(from_agent, {"id": msg_id, "subject": f"External action denied"}, (
            f"SecOps enforcement denied external action for {req_id}:\n{reason}"
        ), run_id=msg.get("run_id", ""))
        return True  # handled (denied), not deferred

    # Recompute payload digest before consuming token
    payload_path = OS_ROOT / payload_path_rel if payload_path_rel else None
    if not payload_path or not payload_path.exists():
        return _deny(f"payload file not found: {payload_path_rel!r}")

    actual_digest = _sha256_file_ren(payload_path)
    if actual_digest != payload_digest:
        return _deny(f"payload digest mismatch at execution time — tampering suspected")

    # Consume the token (atomic, prevents replay)
    ok, reason = _consume_token(req_id, payload_digest)
    if not ok:
        return _deny(f"token check failed: {reason}")

    # Execute the HTTP call
    payload_bytes = payload_path.read_bytes()
    _secops_log("secops_enforcement", "executing",
                f"req_id={req_id} class={action_class} platform={platform} url={target_url[:80]}")
    try:
        req = urllib.request.Request(
            target_url,
            data=payload_bytes,
            method="POST",
        )
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            body = resp.read(4096).decode("utf-8", errors="replace")
        _secops_log("secops_enforcement", "ok",
                    f"req_id={req_id} http_status={status}")
        log.info(f"External action {req_id} executed: HTTP {status}")
        send_reply(from_agent, {"id": msg_id, "subject": f"External action result"}, (
            f"External action executed for {req_id}.\n"
            f"Platform: {platform}\nClass: {action_class}\nHTTP status: {status}\n\n"
            f"Response (truncated):\n{body[:2000]}"
        ), run_id=msg.get("run_id", ""))
    except urllib.error.HTTPError as e:
        body = e.read(2048).decode("utf-8", errors="replace") if e.fp else ""
        _secops_log("secops_enforcement", "http_error",
                    f"req_id={req_id} status={e.code}")
        log.error(f"External action {req_id} HTTP error {e.code}: {body[:200]}")
        send_reply(from_agent, {"id": msg_id, "subject": "External action failed"}, (
            f"External action {req_id} failed: HTTP {e.code}\n\n{body[:1500]}"
        ), run_id=msg.get("run_id", ""))
    except Exception as e:
        _secops_log("secops_enforcement", "error", f"req_id={req_id} err={e}")
        log.error(f"External action {req_id} error: {e}")
        send_reply(from_agent, {"id": msg_id, "subject": "External action error"}, (
            f"External action {req_id} encountered an error: {e}"
        ), run_id=msg.get("run_id", ""))

    return True


# ─────────────────────────────────────────────────────────────────────────────
# Main Loop
# ─────────────────────────────────────────────────────────────────────────────


def process_message(msg_path: Path, rate_limiter: RateLimiter) -> bool:
    """Process a single bus message. Returns True if fully handled,
    False if the message was deferred/left in the inbox for retry."""
    msg = read_message(msg_path)
    if not msg:
        move_to_processed(msg_path)
        return True

    # Validate required fields — a missing id or from would cause a KeyError
    # deeper in processing and leave the file in the inbox forever (poison loop).
    msg_id = msg.get("id") or ""
    from_agent = msg.get("from") or ""
    if not msg_id or not from_agent:
        log.error(
            f"Malformed message {msg_path.name}: missing required field(s) "
            f"id={msg_id!r} from={from_agent!r}; quarantining"
        )
        move_to_processed(msg_path)
        return True

    request_body = msg.get("body", "")
    run_id = msg.get("run_id", "")

    log.info(f"Processing request from {from_agent} ({msg_id}) run_id={run_id or '-'!r}: {request_body[:80]}")

    # External action lane — requires a SecOps verdict token (WP6)
    action = msg.get("action")
    if action:
        result = _execute_external_action(msg, action, from_agent, msg_id)
        move_to_processed(msg_path)
        return result

    try:
        # Check quota
        if not rate_limiter.check_quota():
            log.warning("Daily quota exceeded; deferring request")
            return False  # Leave in inbox; will retry later

        # Deterministic-fetch lane: requester pinned exact queries/URLs.
        # No model fallback here — a hallucinated "scrape" is worse than none.
        if FIRECRAWL_API_KEY and ("SEARCH_QUERIES:" in request_body or "SCRAPE_URLS:" in request_body):
            result = deterministic_fetch(request_body, run_id=run_id, msg_id=msg_id, agent=from_agent)
            if result is None:
                log.warning(f"Deterministic fetch got no pages for {msg_id}")
                result = "FETCH_FAILED: no pages retrieved for the pinned queries/URLs."
            send_reply(from_agent, msg, result, run_id=run_id)
            move_to_processed(msg_path)
            return True

        # Web-grounded research when Firecrawl is available; otherwise (or when
        # no sources can be fetched) fall back to model-only with a disclosure
        # so downstream agents never mistake recall for evidence.
        result = None
        if FIRECRAWL_API_KEY:
            result = web_research(request_body, rate_limiter)
        if result is None:
            if FIRECRAWL_API_KEY:
                log.warning(f"Web research yielded no sources for {msg_id}; falling back to model-only")
            fallback = llm(request_body, rate_limiter)
            if fallback:
                result = (
                    "NOTE: no live web sources available for this reply; "
                    "content is model knowledge only, citations unverified.\n\n" + fallback
                )

        if result:
            send_reply(from_agent, msg, result, run_id=run_id)
        else:
            log.error(f"API call failed for {msg_id}; leaving in inbox for retry")
            return False

        # Move to processed
        move_to_processed(msg_path)
        return True

    except Exception as e:
        log.error(
            f"Unexpected error processing message {msg_id} ({msg_path.name}): {e}; quarantining",
            exc_info=True,
        )
        move_to_processed(msg_path)
        return True


def daemon_loop():
    """Main daemon loop: poll inbox, process messages."""
    rate_limiter = RateLimiter()
    last_heartbeat = time.time()

    log.info("Ren daemon started")
    log.info(
        f"Configuration: API_KEY={'set' if API_KEY else 'MISSING'}, MODEL={MODEL}, "
        f"FIRECRAWL={'set' if FIRECRAWL_API_KEY else 'MISSING (model-only replies)'}"
    )

    while not shutdown_event.is_set():
        try:
            # Heartbeat every 60s
            now = time.time()
            if now - last_heartbeat > 60:
                quota_remaining = DAILY_LIMIT - rate_limiter.requests_today
                log.info(
                    f"Heartbeat: queue_depth=?, quota_remaining={quota_remaining}/{DAILY_LIMIT}"
                )
                last_heartbeat = now

            # Find and process messages
            messages = find_inbox_messages()
            any_deferred = False
            if messages:
                log.info(f"Found {len(messages)} pending message(s)")
                for msg_path in messages[:5]:  # Process up to 5 per loop
                    if shutdown_event.is_set():
                        break
                    if not process_message(msg_path, rate_limiter):
                        any_deferred = True

            # ALWAYS sleep — deferred messages stay in the inbox, and
            # re-scanning them without pause spins the loop (570MB-log incident).
            if not shutdown_event.is_set():
                shutdown_event.wait(
                    ERROR_BACKOFF_SECS if any_deferred else POLL_INTERVAL_SECS
                )

        except Exception as e:
            log.error(f"Daemon loop error: {e}", exc_info=True)
            shutdown_event.wait(ERROR_BACKOFF_SECS)  # Back off on error

    log.info("Ren daemon shutdown complete")


if __name__ == "__main__":
    if not API_KEY:
        log.warning("OPENROUTER_API_KEY not set; Ren will reject all API requests")

    daemon_loop()
