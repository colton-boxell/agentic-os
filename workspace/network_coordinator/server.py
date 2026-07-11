#!/opt/hermes/.venv/bin/python3
"""
Network Coordinator MCP Server — stdio transport.

Rate-limiting, MTU fragmentation, and exponential backoff for all API calls
across the Agentic OS. Prevents burst usage from cascading into monthly budget
failures (root cause: June 2026 OpenRouter limit incident with Priya/Hermes).

Register with Claude Code — add to .claude/settings.json mcpServers:
    "network-coordinator": {
        "command": "python3",
        "args": ["/opt/data/agentic-os-root/workspace/network_coordinator/server.py"]
    }

Environment variables (required for live API execution):
    API_KEY   — bearer token for the configured API endpoint
    BASE_URL  — base URL of the API (e.g. https://openrouter.ai/api/v1)

Tools:
    send_request       — queue a payload; fragments if > AGENTIC_MTU tokens
    get_system_status  — queue depth, backoff state, latency stats, quota remaining
    clear_queue        — flush all pending tasks
"""

import asyncio
import json
import logging
import os
import random
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

import aiohttp

from mcp.server.fastmcp import FastMCP

# ── Constants ─────────────────────────────────────────────────────────────────
AGENTIC_MTU          = 500    # tokens; chunks are AGENTIC_MTU * CHARS_PER_TOKEN chars
CHARS_PER_TOKEN      = 4      # approximation; avoids tiktoken dependency
CHUNK_CHARS          = AGENTIC_MTU * CHARS_PER_TOKEN
MAX_RETRIES          = 5
BASE_DELAY           = 1.0    # seconds; doubles each attempt
MAX_DELAY            = 64.0
MAX_QUEUE_DEPTH      = 500
LOG_PAYLOAD_CHARS    = 100    # chars logged per payload; limits accidental PII logging

# OpenRouter free-tier limits — update these if the account tier changes.
# At <$10 credit: 200 req/day, unknown per-min limit.
# At >$10 credit: 1000 req/day, 20 req/min.
DAILY_LIMIT          = 1000
RATE_LIMIT_PER_MIN   = 20
MIN_INTERVAL_SECS    = 60.0 / RATE_LIMIT_PER_MIN   # 3.0s between requests

EDMONTON_TZ          = ZoneInfo('America/Edmonton')

OS_ROOT           = Path(os.environ.get('OS_ROOT', '/opt/data/agentic-os-root'))
LOGS_DIR          = OS_ROOT / 'system' / 'logs'
STATE_PATH        = OS_ROOT / 'workspace' / 'network_coordinator' / 'state.json'
BUDGET_ALERT_FLAG = OS_ROOT / 'data' / 'vera' / 'budget_alert_flag'

API_KEY  = os.environ.get('API_KEY', '')
BASE_URL = os.environ.get('BASE_URL', '')
MODEL    = os.environ.get('MODEL', 'nvidia/nemotron-3.5-content-safety:free')

# ── Logging ───────────────────────────────────────────────────────────────────
LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [network_coordinator] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(LOGS_DIR / 'network_coordinator.log'),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger('network_coordinator')


# ── Data structures ───────────────────────────────────────────────────────────
@dataclass
class PayloadChunk:
    task_id:      str
    chunk_id:     int
    total_chunks: int
    content:      str
    priority:     int
    created_at:   float = 0.0

    def __post_init__(self):
        if not self.created_at:
            self.created_at = time.time()

    def __lt__(self, other: 'PayloadChunk') -> bool:
        if self.priority != other.priority:
            return self.priority < other.priority
        return self.created_at < other.created_at


# ── MTU Fragmentation ─────────────────────────────────────────────────────────
class MTUFragmenter:
    """
    Splits payload into token-budget-safe chunks.
    Uses a char-count approximation rather than a full tokeniser so this
    module stays dependency-light and runs in any Python 3.10+ environment.
    """

    @staticmethod
    def token_estimate(text: str) -> int:
        return max(1, len(text) // CHARS_PER_TOKEN)

    def fragment(self, payload: str, task_id: str, priority: int) -> list[PayloadChunk]:
        if self.token_estimate(payload) <= AGENTIC_MTU:
            return [PayloadChunk(
                task_id=task_id, chunk_id=1, total_chunks=1,
                content=payload, priority=priority,
            )]

        raw_chunks = [payload[i:i + CHUNK_CHARS] for i in range(0, len(payload), CHUNK_CHARS)]
        total = len(raw_chunks)
        return [
            PayloadChunk(
                task_id=task_id, chunk_id=idx + 1, total_chunks=total,
                content=chunk, priority=priority,
            )
            for idx, chunk in enumerate(raw_chunks)
        ]


# ── Rate limiter ──────────────────────────────────────────────────────────────
class RateLimiter:
    """
    Dual-guard rate limiter:
      - Per-minute: enforces MIN_INTERVAL_SECS (60 / RATE_LIMIT_PER_MIN) between
        requests. Each acquire() waits for its slot — no burst then silence.
      - Per-day: tracks requests sent today (Edmonton calendar date).
        Returns False when DAILY_LIMIT is exhausted; resets at midnight Edmonton.

    Daily count is persisted to state.json so a server restart does not reset
    the counter mid-day (prevents accidental re-burning of a depleted quota).
    """

    def __init__(self, per_minute: int, per_day: int):
        self._per_minute   = per_minute
        self._per_day      = per_day
        self._lock         = asyncio.Lock()
        self._last_sent_at = 0.0
        self._daily_count  = 0
        self._daily_date   = ''   # YYYY-MM-DD Edmonton

    def _today(self) -> str:
        return datetime.now(tz=EDMONTON_TZ).strftime('%Y-%m-%d')

    def _rollover_if_new_day(self):
        today = self._today()
        if self._daily_date != today:
            if self._daily_date:
                log.info('day rollover %s → %s; resetting daily counter (%d used)',
                         self._daily_date, today, self._daily_count)
            self._daily_date  = today
            self._daily_count = 0

    @property
    def daily_remaining(self) -> int:
        self._rollover_if_new_day()
        return max(0, self._per_day - self._daily_count)

    @property
    def daily_used(self) -> int:
        self._rollover_if_new_day()
        return self._daily_count

    @property
    def daily_date(self) -> str:
        return self._daily_date

    def restore(self, count: int, date: str):
        """Restore persisted counter on startup."""
        today = self._today()
        if date == today:
            self._daily_count = count
            self._daily_date  = today
            log.info('quota restored from state: %d/%d used today (%s)',
                     count, self._per_day, today)
        else:
            # Persisted count is from a prior day — start fresh
            self._daily_count = 0
            self._daily_date  = today
            log.info('quota state was from %s (yesterday or older) — counter reset to 0', date)

    async def acquire(self) -> bool:
        """
        Wait for a per-minute slot, then consume one daily request unit.
        Returns False (without sleeping) if the daily quota is already exhausted.
        Callers must NOT make the API call if this returns False.
        """
        async with self._lock:
            self._rollover_if_new_day()

            if self._daily_count >= self._per_day:
                log.warning('daily quota exhausted (%d/%d) — request blocked',
                            self._daily_count, self._per_day)
                return False

            # Enforce minimum inter-request gap
            now     = time.monotonic()
            elapsed = now - self._last_sent_at
            if elapsed < MIN_INTERVAL_SECS:
                wait = MIN_INTERVAL_SECS - elapsed
                log.debug('rate throttle: sleeping %.2fs (gap since last = %.2fs)',
                          wait, elapsed)
                await asyncio.sleep(wait)

            self._last_sent_at  = time.monotonic()
            self._daily_count  += 1
            log.debug('quota slot acquired: %d/%d used today',
                      self._daily_count, self._per_day)
            return True


# ── State persistence ─────────────────────────────────────────────────────────
class StateStore:
    """
    Atomic JSON store for in-flight tasks and daily quota counter.
    Written via temp-file + rename so a crash mid-write never produces a corrupt
    state file. On coordinator restart, all tasks marked 'in_flight' are
    re-enqueued for retry and the daily quota counter is restored.
    """

    _QUOTA_KEY = '_quota'

    def __init__(self, path: Path):
        self._path = path
        self._state: dict = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            try:
                return json.loads(self._path.read_text())
            except (json.JSONDecodeError, OSError):
                log.warning('state.json unreadable — starting fresh')
        return {}

    def _flush(self):
        tmp = self._path.with_suffix('.json.tmp')
        try:
            tmp.write_text(json.dumps(self._state, indent=2))
            tmp.replace(self._path)
        except OSError as e:
            log.error('state flush failed (path=%s): %s', self._path, e)

    # ── chunk tracking ──

    def save(self, chunk: PayloadChunk, status: str = 'in_flight'):
        key = f'{chunk.task_id}:{chunk.chunk_id}'
        self._state[key] = {
            'task_id':         chunk.task_id,
            'chunk_id':        chunk.chunk_id,
            'total_chunks':    chunk.total_chunks,
            'priority':        chunk.priority,
            'status':          status,
            'payload_excerpt': chunk.content[:LOG_PAYLOAD_CHARS],
            'payload':         chunk.content,
            'saved_at':        time.time(),
        }
        self._flush()

    def remove(self, task_id: str, chunk_id: int):
        self._state.pop(f'{task_id}:{chunk_id}', None)
        self._flush()

    def all_in_flight(self) -> list[dict]:
        return [v for v in self._state.values()
                if isinstance(v, dict) and v.get('status') == 'in_flight']

    def clear(self):
        # Preserve quota across a queue clear
        quota = self._state.get(self._QUOTA_KEY)
        self._state = {}
        if quota:
            self._state[self._QUOTA_KEY] = quota
        self._flush()

    def __len__(self) -> int:
        # Don't count the quota metadata entry
        return sum(1 for k in self._state if k != self._QUOTA_KEY)

    # ── quota persistence ──

    def save_quota(self, rate_limiter: 'RateLimiter'):
        self._state[self._QUOTA_KEY] = {
            'daily_count': rate_limiter.daily_used,
            'daily_date':  rate_limiter.daily_date,
        }
        self._flush()

    def load_quota(self) -> Optional[dict]:
        q = self._state.get(self._QUOTA_KEY)
        if isinstance(q, dict) and 'daily_count' in q and 'daily_date' in q:
            return q
        return None


# ── Core coordinator ──────────────────────────────────────────────────────────
class NetworkCoordinator:
    def __init__(self):
        self.queue        = asyncio.PriorityQueue()
        self.state        = StateStore(STATE_PATH)
        self.fragmenter   = MTUFragmenter()
        self.rate_limiter = RateLimiter(RATE_LIMIT_PER_MIN, DAILY_LIMIT)
        self.worker_task: Optional[asyncio.Task] = None
        self.backoff_status = {'active': False, 'retries': 0, 'next_retry_at': 0.0}
        self._latency_samples: list[float] = []
        self._completed  = 0
        self._failed     = 0

    async def start(self):
        # Restore persisted quota counter before re-enqueuing in-flight tasks
        saved_quota = self.state.load_quota()
        if saved_quota:
            self.rate_limiter.restore(
                count=saved_quota['daily_count'],
                date=saved_quota['daily_date'],
            )
        await self._recover_inflight()
        self.worker_task = asyncio.create_task(self._worker(), name='nc-worker')
        log.info('coordinator started — queue_depth=%d  quota_remaining=%d/%d',
                 self.queue.qsize(), self.rate_limiter.daily_remaining, DAILY_LIMIT)

    async def stop(self):
        if self.worker_task and not self.worker_task.done():
            self.worker_task.cancel()
            try:
                await self.worker_task
            except asyncio.CancelledError:
                pass

    async def _recover_inflight(self):
        pending = self.state.all_in_flight()
        if not pending:
            return
        log.info('recovering %d in-flight chunks from state.json', len(pending))
        for record in pending:
            if 'payload' in record:
                content = record['payload']
            else:
                log.warning(
                    '[%s] chunk %s recovering from truncated excerpt only — '
                    'full payload not in state (record pre-dates fix)',
                    record['task_id'], record['chunk_id'],
                )
                content = record['payload_excerpt']
            chunk = PayloadChunk(
                task_id=record['task_id'],
                chunk_id=record['chunk_id'],
                total_chunks=record['total_chunks'],
                priority=record['priority'],
                content=content,
                created_at=record['saved_at'],
            )
            await self.queue.put(chunk)

    async def _worker(self):
        while True:
            chunk: PayloadChunk = await self.queue.get()
            try:
                t0 = time.time()
                await self._execute_with_backoff(chunk)
                latency_ms = (time.time() - t0) * 1000
                self._record_latency(latency_ms)
                self.state.remove(chunk.task_id, chunk.chunk_id)
                self._completed += 1
                log.info('[%s] chunk %d/%d done (%.0fms)',
                         chunk.task_id, chunk.chunk_id, chunk.total_chunks, latency_ms)
            except Exception as exc:
                self._failed += 1
                log.error('[%s] chunk %d/%d permanently failed: %s',
                          chunk.task_id, chunk.chunk_id, chunk.total_chunks, exc)
            finally:
                self.queue.task_done()

    async def _execute_with_backoff(self, chunk: PayloadChunk):
        delay = BASE_DELAY
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                self.backoff_status.update({'active': False, 'retries': attempt - 1})
                await self._execute(chunk)
                self.backoff_status['retries'] = 0
                return
            except Exception as exc:
                err_str = str(exc).lower()
                if 'daily quota exhausted' in err_str:
                    self._flag_budget_error(exc)
                    log.error('[%s] daily quota exhausted — aborting retries immediately',
                              chunk.task_id)
                    raise
                if attempt == MAX_RETRIES:
                    log.error('[%s] max retries (%d) exhausted: %s',
                              chunk.task_id, MAX_RETRIES, exc)
                    raise
                if '403' in err_str or 'budget' in err_str or 'limit exceeded' in err_str:
                    self._flag_budget_error(exc)
                jitter    = delay * 0.1 * (2 * random.random() - 1)
                sleep_for = min(delay + jitter, MAX_DELAY)
                log.warning('[%s] attempt %d/%d failed (%s) — backoff %.1fs',
                            chunk.task_id, attempt, MAX_RETRIES, exc, sleep_for)
                self.backoff_status.update({
                    'active':         True,
                    'retries':        attempt,
                    'next_retry_at':  time.time() + sleep_for,
                })
                await asyncio.sleep(sleep_for)
                delay = min(delay * 2, MAX_DELAY)

    async def _execute(self, chunk: PayloadChunk):
        if not API_KEY or not BASE_URL:
            raise RuntimeError(
                'API_KEY and BASE_URL must be set in environment — '
                'server will queue tasks but cannot execute them'
            )

        # Proactive rate limiting: wait for per-minute slot; abort if daily quota gone
        allowed = await self.rate_limiter.acquire()
        if not allowed:
            self._flag_budget_error(
                RuntimeError(f'daily quota exhausted ({DAILY_LIMIT} req/day)')
            )
            raise RuntimeError(
                f'daily quota exhausted — {DAILY_LIMIT} requests sent today '
                f'(resets midnight Edmonton). Flagged Vera budget alert.'
            )

        # Persist updated quota so a crash doesn't lose the counter
        self.state.save_quota(self.rate_limiter)

        headers = {
            'Authorization': f'Bearer {API_KEY}',
            'Content-Type':  'application/json',
        }
        body = {
            'model':    MODEL,
            'messages': [{'role': 'user', 'content': chunk.content}],
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f'{BASE_URL}/chat/completions',
                json=body,
                headers=headers,
            ) as resp:
                if resp.status == 429 or resp.status >= 500:
                    text = await resp.text()
                    raise aiohttp.ClientResponseError(
                        resp.request_info, resp.history,
                        status=resp.status, message=text,
                    )
                resp.raise_for_status()
                return await resp.json()

    def _flag_budget_error(self, exc: Exception):
        """Touch Vera's budget alert flag so the budget_exceeded_alert rule fires."""
        try:
            BUDGET_ALERT_FLAG.parent.mkdir(parents=True, exist_ok=True)
            BUDGET_ALERT_FLAG.touch()
            log.warning('budget error flagged for Vera: %s', exc)
        except OSError as e:
            log.error('could not write budget alert flag: %s', e)

    def _record_latency(self, ms: float):
        self._latency_samples.append(ms)
        if len(self._latency_samples) > 100:
            self._latency_samples = self._latency_samples[-100:]

    def avg_latency_ms(self) -> float:
        if not self._latency_samples:
            return 0.0
        return sum(self._latency_samples) / len(self._latency_samples)


# ── Singleton coordinator + lifespan ─────────────────────────────────────────
_coordinator = NetworkCoordinator()


@asynccontextmanager
async def lifespan(app):
    await _coordinator.start()
    log.info('network_coordinator MCP server ready')
    yield
    await _coordinator.stop()
    log.info('network_coordinator MCP server shut down')


# ── MCP server ────────────────────────────────────────────────────────────────
mcp = FastMCP('network-coordinator', lifespan=lifespan)


@mcp.tool()
async def send_request(payload: str, priority: int = 5) -> str:
    """
    Accept a payload, fragment if > AGENTIC_MTU (500 tokens), and enqueue.

    Args:
        payload:  Content to send to the API.
        priority: 1 (urgent) to 10 (background). Default 5.

    Returns:
        JSON — status, task_id, chunk count, queue depth, quota remaining.
    """
    if _coordinator.queue.qsize() >= MAX_QUEUE_DEPTH:
        log.warning('queue full (%d) — rejecting', MAX_QUEUE_DEPTH)
        return json.dumps({
            'status': 'rejected',
            'reason': f'queue at capacity ({MAX_QUEUE_DEPTH} items)',
        })

    remaining = _coordinator.rate_limiter.daily_remaining
    if remaining == 0:
        log.warning('daily quota exhausted — rejecting send_request')
        return json.dumps({
            'status':          'rejected',
            'reason':          f'daily quota exhausted ({DAILY_LIMIT} req/day); resets midnight Edmonton',
            'quota_remaining': 0,
        })

    task_id = str(uuid.uuid4())[:8]
    chunks  = _coordinator.fragmenter.fragment(payload, task_id, priority)

    for chunk in chunks:
        _coordinator.state.save(chunk)
        await _coordinator.queue.put(chunk)

    log.info('[%s] queued %d chunk(s) priority=%d "%s..."',
             task_id, len(chunks), priority, payload[:LOG_PAYLOAD_CHARS])

    return json.dumps({
        'status':          'queued',
        'task_id':         task_id,
        'chunks':          len(chunks),
        'fragmented':      len(chunks) > 1,
        'queue_depth':     _coordinator.queue.qsize(),
        'quota_remaining': remaining,
        'rate_limit':      f'{RATE_LIMIT_PER_MIN} req/min, {DAILY_LIMIT} req/day',
    })


@mcp.tool()
async def get_system_status() -> str:
    """
    Return current queue depth, backoff state, latency averages, API config status,
    and rate-limit quota.
    """
    bs  = _coordinator.backoff_status
    nra = bs.get('next_retry_at', 0)
    rl  = _coordinator.rate_limiter
    return json.dumps({
        'queue_depth':        _coordinator.queue.qsize(),
        'inflight_tracked':   len(_coordinator.state),
        'backoff_active':     bs['active'],
        'backoff_retries':    bs['retries'],
        'next_retry_at':      (
            datetime.fromtimestamp(nra, tz=timezone.utc).isoformat()
            if nra > time.time() else 'not scheduled'
        ),
        'avg_latency_ms':     round(_coordinator.avg_latency_ms(), 1),
        'completed':          _coordinator._completed,
        'failed':             _coordinator._failed,
        'api_key_set':        bool(API_KEY),
        'base_url_set':       bool(BASE_URL),
        'agentic_mtu':        AGENTIC_MTU,
        'chunk_chars':        CHUNK_CHARS,
        'rate_limit_per_min': RATE_LIMIT_PER_MIN,
        'daily_limit':        DAILY_LIMIT,
        'daily_used':         rl.daily_used,
        'daily_remaining':    rl.daily_remaining,
        'quota_resets':       'midnight America/Edmonton',
        'min_interval_secs':  MIN_INTERVAL_SECS,
    })


@mcp.tool()
async def clear_queue() -> str:
    """
    Flush all pending tasks and restart the background worker cleanly.
    The daily quota counter is NOT reset — only the task queue is cleared.
    """
    await _coordinator.stop()

    cleared = 0
    while not _coordinator.queue.empty():
        try:
            _coordinator.queue.get_nowait()
            cleared += 1
        except asyncio.QueueEmpty:
            break

    _coordinator.state.clear()
    _coordinator.worker_task = asyncio.create_task(
        _coordinator._worker(), name='nc-worker'
    )
    log.info('queue cleared — %d items flushed (quota counter preserved)', cleared)

    return json.dumps({
        'status':          'cleared',
        'flushed':         cleared,
        'daily_remaining': _coordinator.rate_limiter.daily_remaining,
    })


if __name__ == '__main__':
    mcp.run(transport='stdio')
