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

# ─────────────────────────────────────────────────────────────────────────────
# Constants & Setup
# ─────────────────────────────────────────────────────────────────────────────

OS_ROOT = Path(os.environ.get("OS_ROOT", "/opt/data/agentic-os-root"))
BUS_DIR = OS_ROOT / "system" / "bus"
LOGS_DIR = OS_ROOT / "system" / "logs"
STATE_PATH = OS_ROOT / "workspace" / "network_coordinator" / "state.json"

API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
API_URL = "https://openrouter.ai/api/v1/chat/completions"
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
        self.last_reset_date = datetime.now().date()

    def check_quota(self):
        """Check if we have quota remaining today."""
        today = datetime.now().date()
        if today != self.last_reset_date:
            self.requests_today = 0
            self.last_reset_date = today
            log.info(f"Daily quota reset: {self.requests_today}/{DAILY_LIMIT}")

        return self.requests_today < self.daily_quota

    def wait_rate_limit(self):
        """Enforce per-minute rate limit."""
        elapsed = time.time() - self.last_request_time
        if elapsed < MIN_INTERVAL_SECS:
            wait_time = MIN_INTERVAL_SECS - elapsed
            log.debug(f"Rate limit: sleeping {wait_time:.2f}s")
            time.sleep(wait_time)

    def record_request(self):
        """Record a successful API request."""
        self.last_request_time = time.time()
        self.requests_today += 1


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

    from_agent = msg.get("from")
    request_body = msg.get("body", "")

    log.info(f"Processing request from {from_agent} ({msg['id']}): {request_body[:80]}")

    # Check quota
    if not rate_limiter.check_quota():
        log.warning("Daily quota exceeded; deferring request")
        return False  # Leave in inbox; will retry later

    # Rate limit
    rate_limiter.wait_rate_limit()

    # Call external API
    result = call_external_api(request_body)

    if result:
        rate_limiter.record_request()
        send_reply(from_agent, msg, result)
    else:
        log.error(f"API call failed for {msg['id']}; leaving in inbox for retry")
        return False

    # Move to processed
    move_to_processed(msg_path)
    return True


def daemon_loop():
    """Main daemon loop: poll inbox, process messages."""
    rate_limiter = RateLimiter()
    last_heartbeat = time.time()

    log.info("Ren daemon started")
    log.info(f"Configuration: API_KEY={'set' if API_KEY else 'MISSING'}, MODEL={MODEL}")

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
