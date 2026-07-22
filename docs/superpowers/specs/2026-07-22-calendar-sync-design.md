# Two-Way Google Calendar Sync — Design

**Date:** 2026-07-22
**Chore:** #5 of 5 (session chores)
**Status:** Design — approved verbally, spec for review

## Problem

Colton's real job schedule (entered manually in Google Calendar) isn't accounted
for by the OS, and the OS's own recurring commitments (martial-arts training,
grocery day, study drills) don't appear on his calendar. He wants a two-way
integration: the OS **reads** his calendar for availability, **writes** its
commitments, and **flags conflicts** rather than silently double-booking.

## Context / feasibility (verified)

- Calendar = **Google Calendar**. Env already has `GOOGLE_CLIENT_ID`,
  `GOOGLE_CLIENT_SECRET`, `GOOGLE_CREDENTIALS_PATH`
  (`/opt/data/life/martial_arts/client_secret_…json`), `GOOGLE_TOKEN_PATH`
  (`/opt/data/life/.google_token.json`).
- Google API Python libs (`googleapiclient`, `google.oauth2`,
  `google_auth_oauthlib`) are installed in both the Hermes venv and system python.
- **Gap:** the credential JSON and token files are **missing** — calendar was set
  up but never finished. A one-time OAuth consent (user-run) is required before
  live sync works. No existing code uses these creds.

## Decisions (from brainstorming)

- **Write target:** the **primary** calendar; OS events are tagged OS-owned so
  the OS only ever creates/updates/deletes **its own** events. Manual events are
  strictly read-only.
- **Availability (read):** busy blocks are read across **all** the user's
  calendars; any non-OS **timed, opaque** event is a busy block. **All-day
  events and events marked "free"/`transparency: transparent` are ignored** (they
  are informational and would otherwise over-block whole days — false positives).
- **Events to write (v1):** martial-arts training grid (incl. documented
  precedence rules), grocery Saturday block, study/drill sessions — all defined in
  a new `calendar_events.yaml` config (not parsed from prose at runtime).
- **Conflict policy:** create the non-conflicting OS events; for a desired OS
  event that overlaps a manual/work busy block, **skip creating it** and send a
  **Telegram alert** so the user resolves it. No interactive reschedule loop in
  v1; re-run picks it up once the conflict clears (idempotent).
- **Alert dedupe:** conflicts already alerted are tracked in
  `system/state/calendar_conflicts_alerted.json` (keyed by the desired event's
  stable key); a conflict is only alerted **once** (until it clears and recurs),
  so a standing recurring conflict does not spam every daily run.

## Components

### 1. `workspace/calendar_sync/google_calendar.py`
Thin Google Calendar client. Responsibilities:
- **Auth:** load creds from `GOOGLE_CREDENTIALS_PATH`, token from
  `GOOGLE_TOKEN_PATH`; auto-refresh with the refresh token; raise a clear error if
  the token is missing/invalid (caller alerts via Telegram).
- `list_calendar_ids() -> list[str]` — all calendars the user can read.
- `list_busy(time_min, time_max) -> list[(start, end, summary, calendar_id)]` —
  busy intervals across all calendars, **excluding all-day events and events with
  `transparency == "transparent"` (free)**.
- `list_owned(time_min, time_max) -> dict[key, event]` — existing OS-tagged events
  (via `extendedProperties.private.agentic_os`).
- `upsert_event(desired) -> None` / `delete_event(event_id) -> None` — create or
  patch by matching `agentic_os` key; delete only OS-owned events.
Scope requested: `https://www.googleapis.com/auth/calendar` (read + write).

### 2. `workspace/calendar_sync/calendar_auth.py` (`--setup`)
One-time OAuth bootstrap: run the installed-app / device consent flow using the
client_secret at `GOOGLE_CREDENTIALS_PATH`, request the calendar scope, and write
the resulting token to `GOOGLE_TOKEN_PATH`. **User runs this once and authorizes
in a browser.** Prints clear next steps if the client_secret file is absent.

### 3. `workspace/calendar_sync/calendar_events.yaml` (new config)
Source of truth for OS recurring events. Each entry: `key_prefix`, `title`,
`rrule`-ish schedule (day-of-week + time + duration), `category`, optional
`priority` for internal precedence (e.g. Alliance boxing > Ludus Gi on Tue/Thu,
per `martial_arts/strength_and_conditioning/calendar_and_scheduling.md`). Seeded
with the training grid, a Saturday grocery block, and study-drill blocks.

### 4. `workspace/calendar_sync/event_sources.py`
Pure expansion: `expand(config, window_start, window_end) -> list[DesiredEvent]`.
Each `DesiredEvent` has a **stable key** `f"{key_prefix}:{date}"` for idempotency,
plus start/end/title/category. Applies internal precedence rules to drop
lower-priority events that collide with a higher-priority OS event.

### 5. `workspace/calendar_sync/calendar_sync.py`
Orchestrator (+ `--dry-run`):
1. Window = today .. +14 days.
2. `desired = event_sources.expand(config, window)`.
3. `busy = client.list_busy(window)` (non-OS events).
4. Partition desired into **conflicting** (overlaps a busy block) vs **clear**.
5. Reconcile **clear** events against `client.list_owned(window)`: create missing,
   patch changed, delete owned-but-no-longer-desired. Never touch untagged events.
6. For **conflicting** events: ensure they are NOT created (delete if a prior run
   created one that now conflicts), collect for the alert.
7. Load the alerted-conflicts state; alert only on **newly** conflicting keys;
   write back the current conflicting-key set (so cleared conflicts can re-alert
   if they recur). If any new conflicts, send a Telegram digest via
   `system/scripts/send_telegram.sh`.
8. Log to `system/logs/calendar_sync.log` (structured).

### 6. Cron
`0 5 * * * <python> calendar_sync.py >> system/logs/calendar_sync.log 2>&1`
(daily 05:00 America/Edmonton). Interpreter: `/opt/hermes/venv/bin/python`.

## Data flow

```
cron (daily 05:00)
  → expand calendar_events.yaml → desired[] (stable keys, precedence applied)
  → client.list_busy(all calendars) → busy[]
  → clear vs conflicting = partition(desired, busy)
  → reconcile clear[] onto primary (create/patch/delete OS-owned only)
  → conflicting[] held + Telegram conflict digest
```

## Error handling

- Missing/invalid token → log ERROR + one Telegram alert ("calendar auth needed —
  run calendar_auth.py --setup"); exit non-zero. No writes attempted.
- Google API error on a single event → log, skip that event, continue; exit
  non-zero so failures are visible.
- Never delete or modify an event lacking our `agentic_os` extendedProperty.
- `--dry-run` performs reads + prints the create/patch/delete/conflict plan; makes
  no writes and sends no Telegram.

## Testing / "done when"

- Unit: `event_sources.expand` — correct events + stable keys for a known window;
  precedence drops the right collisions (Alliance > Ludus Gi Tue/Thu).
- Unit: conflict partition — overlap logic (touching edges, containment, no
  overlap) is correct; all-day and `transparent` events are excluded from busy.
- Unit: alert dedupe — a standing conflict alerts once; a cleared-then-recurring
  conflict alerts again; state round-trips.
- Unit: reconciliation against a **mock client** — creates missing, patches
  changed, deletes owned-but-undesired, and **never** touches untagged events;
  re-run is a no-op (idempotent).
- Unit: auth error path raises the typed error the orchestrator turns into a
  Telegram alert.
- Live (after user OAuth): `--dry-run` prints a sane plan; a real run creates the
  events on the primary calendar; a second run is idempotent; a deliberately
  overlapping manual event produces a Telegram conflict alert and no double-book.
- Cron line present.

## Out of scope (v1)

- Interactive reschedule over Telegram (conflicts are surfaced, not negotiated).
- Dynamic study scheduling from spaced-repetition state — drills are fixed config
  blocks for now.
- Two-way editing of *manual* events (OS never modifies non-OS events).
- Multiple attendees / invites / reminders beyond a default popup.

## Invariant note

Writing to the user's own Google Calendar is a new external-write capability. It is
sanctioned because the user explicitly requested it and the sync only ever writes
**OS-owned** events (tagged), never contacts third parties, and surfaces conflicts
to the user's own Telegram. Recorded here for the audit trail.
