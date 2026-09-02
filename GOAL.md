# GOAL.md — Agentic OS North Star

*Read by Iris (portfolio planning) and Vera (synthesis context). This is the
single source of truth for what the OS is for — no project or agent output
should contradict it.*

---

## The goal

Grow **the Chinook Brief** — a research brief on the latest in AI technology,
sourced and synthesized from reliable feeds — into a durable, single revenue
stream. Tracked in `data/finance/revenue_ledger.csv` (stream taxonomy in
`workspace/platform_accounting/scripts/ledger.py`), reported via
`workspace/platform_accounting` (weekly cron `finance.pipeline`, Sun 18:30).

## The one stream

| Stream | Canonical id | Workspace | Stage |
|---|---|---|---|
| Chinook Brief | `chinook_brief` | `workspace/research_synthesis` + `workspace/chinook_site` | Earning — monthly research brief; distribution pipe live (site + daily posts + autonomous publish, since 2026-08-22/26) — referral-sessions gate (Sequencing 3) not yet independently re-measured post-launch |

> Amendment 2026-09-01 (Colton): dropped the `website_leads` and
> `gym_management` streams and the `products` umbrella (Starter Kit) —
> multi-stream strategy wasn't working. The OS now runs exclusively on
> Chinook Brief: reliable news/research synthesis from the latest in AI. No
> other stream is grown or funded. A stream stalling silently between "built"
> and "running end-to-end on its own" is the one failure mode the OS exists
> to prevent.

## The content engine

One shared pipe: `Orion (ingest) → drafts pool → human review → Postiz → one
connected channel`, dedicated to Chinook Brief distribution. A new content
line is added by registering a project against the existing pipe, not by
standing up a second one (tenet 6).

Cadence is a funnel shape, unlocked by measured signal, not by calendar date:

- **Daily** (reach, free) — Orion digest → one short social post. Ships first.
- **Weekly** (trust, free) — longform article. Unlocks once 30-day GA4 referral
  sessions are non-zero and the daily line has run 14 consecutive days.
- **Monthly** (paid artifact) — research brief on Payhip. Unlocks once the
  weekly line shows measurable click-through to a product page.

Ceiling (tenet 4): daily cadence only, ≤1 post/day, drawn from the Orion-fed
drafts pool. An empty pool pauses the line — it does not publish unreviewed
content. All three tiers run on `:free` models; the monthly tier's quality bar
is what free-tier inference plus human review can actually produce.

## Sequencing

Gates, in order, that keep this a distribution plan rather than a production
plan:

1. Orion runs on schedule with a non-empty log — nothing downstream starts
   until its digest exists daily. **Met** — daily digests since 2026-08-19.
2. One allowlisted Postiz channel is connected and one post has gone out
   through the human-approval path end to end. **Met** — LinkedIn + Bluesky,
   autonomous Vera pickup proven 2026-08-26.
3. GA4 30-day referral sessions are non-zero — the one number that says
   distribution exists. Until then: no new cadence, no new content beyond
   what has already shipped (site + daily line), and the paywalled monthly
   artifact stays free-tier abstract only, no paid escalation without this
   gate. **Amended 2026-08-27:** the site itself was the missing referral
   *destination*, not something this gate could stay closed for — referral
   sessions cannot go non-zero when there is nowhere to refer to. Site +
   daily line shipped first as that destination (`workspace/chinook_site`,
   live since 2026-08-22); weekly and monthly cadence remain gated on this
   number via `content_gates.json` (Session 11), not on calendar date.
4. No second stream shares the content pipe. It stays dedicated to Chinook
   Brief.

## The ship

Every project is held to six architecture tenets, defined and mechanically
checked in `ARCHITECTURE.md` / `system/scripts/architecture_audit.py`:

1. **Idempotent** — every scheduled write path states what makes rerunning it safe.
2. **Self-healing** — every scheduled process states what happens if it crashes mid-run.
3. **Autonomous** — an agent's stated authority always matches a real, declared capability.
4. **Scalable** — every scheduled loop states its own ceiling.
5. **Self-improving** — every agent has a real `LEARNINGS.md`.
6. **Extensible** — new capability is added by registering a project, not editing shared code.

A tenet gap doesn't block registration — it's logged
(`system/logs/architecture_gaps.jsonl`) and either closed by the
`devops.medic` repair loop or surfaced to the human digest.

## How the OS serves the goal

Vera (`executive.orchestrator`) orchestrates on schedule; Iris (`executive.planner`) plans —
regenerating `docs/TODO.md` from this file plus filesystem state. Registered
agents are `advisory` by default: they produce output for human review, not
external action, unless the manifest states otherwise. Inference runs
free-tier only, through Hermes via the loopback OmniRoute proxy.

## Standing constraints

- No agent output reaches an external platform or person without human
  approval (sole exception: `executive.chief_of_staff` → Telegram).
- Never fabricate or infer data — read it from source files.
- Free-tier (`:free`) models only, except the monthly Chinook Brief research
  artifact, which is explicitly authorized to escalate to paid `claude -p`
  (the same `build:` worktree path as manual builds) to lift the free-tier
  quality ceiling on that one paywalled artifact. Daily and weekly stay on
  `:free`. No other new paid API dependency without explicit human approval.
- Content cadence expands only on measured signal (see Sequencing), never on a
  fixed schedule alone. A stream at 90+ days and $0 revenue gets a written
  re-decision, not more content volume.

