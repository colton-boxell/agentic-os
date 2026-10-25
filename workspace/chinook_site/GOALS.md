> **RETIRED 2026-10-25.** See RETIRED.md. The goals below are historical.

# GOALS — chinook_site

## Goal
Serve the Chinook Brief's daily/weekly/monthly content on a permanent,
owned URL, and carry each approved day's post from Orion's digest through
to the live site and the connected social channels — reliably, on a
schedule, unattended.

## Current stage: live, hardening in progress
Site has served real daily posts since 2026-08-22
(`https://chinook.srv1698338.hstgr.cloud`); the approve → deploy → post
chain has run both by hand and picked up autonomously by a real Vera pass
(2026-08-26 23:00:02). Known open reliability gaps (see `LEARNINGS.md` and
the distribution plan's Session 12): an argv-limit crash in the Hermes call
and a silent missing-post day (2026-08-24) that no alert caught.

## The project is "done when"
- A day's cadence (daily post + 2/3 social platforms) requires zero manual
  intervention from Orion's 06:00 digest through a Telegram approval to a
  live, linked social post — proven by an unattended run, not a hand-run.
- A missing daily post is caught and alerted the same day it goes missing,
  not discovered in a later audit.
- `python3 system/scripts/architecture_audit.py --project chinook_site`
  reports zero open gaps.

## Validation bar
14 consecutive days of `src/content/daily/<date>.md` with no gap, GA4 30-day
referral sessions non-zero (the OS-wide gate — see `GOAL.md` §Sequencing),
and the log-truncation/argv-crash issues in `LEARNINGS.md` closed.
