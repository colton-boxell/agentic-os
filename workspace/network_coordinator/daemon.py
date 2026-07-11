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
import json
import logging
import logging.handlers
import os
import signal
import sys
import time
import urllib.request
import urllib.error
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
STATE_PATH = OS_ROOT / "workspace" / "network_coordinator" / "state.json"

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Firecrawl — real web access. When set, research requests are answered from
# fetched pages (search -> scrape -> synthesize with citations) instead of
# model memory alone.
FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
FIRECRAWL_SEARCH_URL = "https://api.firecrawl.dev/v1/search"
MAX_SEARCH_QUERIES = 3
RESULTS_PER_QUERY = 3
MAX_SOURCES = 8
CHARS_PER_SOURCE = 4000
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
    inbox = BUS_DIR / "system.network_coordinator" / "inbox"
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


def send_reply(originator_id: str, request_msg: dict, response_body: str):
    """Send a reply back to the originating agent."""
    reply = {
        "id": f"re-{request_msg['id']}-{int(time.time())}",
        "from": "system.network_coordinator",
        "to": originator_id,
        "subject": f"Re: {request_msg.get('subject', 'Request')}",
        "body": response_body,
        "thread": request_msg.get("id"),
        "type": "memo",
        "ts": datetime.now().isoformat(),
    }

    # Write to originating agent's inbox
    agent_inbox = BUS_DIR / originator_id / "inbox"
    agent_inbox.mkdir(parents=True, exist_ok=True)
    reply_path = agent_inbox / f"{reply['id']}.json"
    reply_path.write_text(json.dumps(reply, indent=2))
    log.info(f"Reply sent to {originator_id}: {reply['id']}")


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
        for src in firecrawl_search(query):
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

    log.info(f"Processing request from {from_agent} ({msg_id}): {request_body[:80]}")

    try:
        # Check quota
        if not rate_limiter.check_quota():
            log.warning("Daily quota exceeded; deferring request")
            return False  # Leave in inbox; will retry later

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
            send_reply(from_agent, msg, result)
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
