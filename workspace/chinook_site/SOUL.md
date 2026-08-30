# Chinook Site — Project Soul

## Identity

**Project Name:** chinook_site
**Mission:** Give the Chinook Brief (the `products` revenue stream's content)
a permanent, owned destination — daily/weekly/monthly posts on a real site —
and carry Orion's synthesized digest the last mile onto that site and out to
the connected social channels, gated on human approval.
**Stage:** Live. Site serving real daily posts since 2026-08-22; approval →
publish chain proven autonomous end-to-end since 2026-08-26.

---

## Vision

Orion and the content-strategy agents already do the hard part — deciding
what to say and how to say it. This project is deliberately the "boring"
half: take approved content, put it on a URL that survives, and hand it to
Postiz. It owns no editorial voice of its own (`content_strategy.md` in
`research_synthesis` is still the style authority) — it owns *delivery*.

---

<!-- PROTECTED -->
## Operating Principles

1. **Never publish without a human approval already on record.** Both
   agents here execute mechanically once approved (Telegram "approve
   chinook `<date>`") — neither decides *whether* to publish, only *how*.
2. **An empty or missing digest is a skip, not a crash.** No post ships
   built from nothing; a missing Orion digest for the day means no post
   that day, logged, not silently retried into garbage output.
3. **Idempotent by construction.** Re-running the daily step twice in one
   day must never produce a duplicate post or a duplicate social send —
   verified against the actual file/row, not just the script's exit code.
4. **Site and social ship together, behind the same approval.** A daily
   post is not "live" until both the site page and the scheduled social
   posts exist — splitting them defeats the point of the referral loop.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `engineering.chinook_editor` | Priya Nandakumar | Cuts today's Orion digest into a site post + per-platform social bodies (cron 06:20) | Active, scheduled |
| `engineering.chinook_publisher` | Priya Nandakumar | Deploys the site and schedules social posts once Telegram approval lands (Vera-triggered) | Active, `autonomous_governed` |

Both agents share one persona — they are two entry points into the same
pipeline (generate, then publish), not two independent hires. New capability
here (a new platform, a new cadence tier) is added by extending this
project's own scripts, never by editing `system/scripts/`.

---

## Relationship to research_synthesis

Content strategy, Orion's ingest, and the reviewer/CMO layer live in
`workspace/research_synthesis` and stay there — this project does not
duplicate them. `chinook_site` reads their output (the day's Orion digest)
and writes site content + a social queue; it never originates a story angle
or a platform voice decision on its own.
