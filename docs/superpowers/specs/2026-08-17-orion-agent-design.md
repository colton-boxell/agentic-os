# Orion — AI/Infra News Intel Agent

**Date:** 2026-08-17
**Status:** approved for implementation
**Project:** `workspace/research_synthesis/` (existing project — "The Chinook Brief")

## Goal

Add a third agent, Orion, to research_synthesis. Orion ingests a fixed set of
technical RSS/blog feeds (cloud AI, frontier labs, open-source tooling),
filters for high-signal infrastructure/orchestration content, and produces a
daily structured digest that (a) becomes raw input for James Okafor's
research synthesis work and Alex Reyes's content pipeline, and (b) surfaces
"this technology should be integrated into the platform" signals as Kanban
proposals for board review.

Out of scope for v1: automatic wiring into the social/PDF publication
pipeline (Alex/James read Orion's output manually), any new Ren capability,
and any classification model beyond the fixed per-source category tags.

## Why this shape

The obvious approach — install the `agent-reach` CLI (feedparser-backed,
does its own HTTP per channel) — would give Orion direct network access.
That's a hard invariant violation: all agent network egress routes through
Ren (`devops.network_coordinator`), which relays via Firecrawl
(`firecrawl_scrape`/`firecrawl_search`) with a crawl4ai fallback, not via
arbitrary pip packages making their own requests. Ren has no raw-HTTP or
raw-XML passthrough today, only markdown-converted scrape — extending that
is a devops-owned change and out of scope here. Orion therefore treats
Ren's markdown output as the ceiling on parse fidelity for v1 (see
"Known ceiling" below) rather than requesting a Ren change.

## Components

```
workspace/research_synthesis/
  intel/
    SOUL.md          # Orion persona/mission
    MEMORY.md
    LEARNINGS.md      # tenet 5 requirement
    feeds.yaml        # 8 source URLs, each pre-tagged category + keyword list
  PROJECT.yaml         # +1 entry in agents: list

workspace/scripts/
  orion_ingest.sh      # cron entrypoint: sources common.sh, calls the python core
  orion_ingest.py       # fetch-request, poll, parse, filter, synthesize, write, propose
  test_orion_ingest.py  # assert-based self-check (parser, filter, idempotency skip)

data/research/orion/
  YYYY-MM-DD.md         # one digest file per calendar day
```

## Feed list (`intel/feeds.yaml`)

| URL | Category |
|---|---|
| aws.amazon.com/blogs/machine-learning/feed/ | Infrastructure |
| cloud.google.com/blog/topics/ai-ml/rss | Infrastructure |
| azure.microsoft.com/.../artificial-intelligence/feed/ | Infrastructure |
| blog.cloudflare.com/rss/ | Infrastructure |
| huggingface.co/blog/feed.xml | Open-Source Tooling |
| news.ycombinator.com/rss | Open-Source Tooling |
| openai.com/news/rss.xml | Frontier Lab |
| deepmind.google/blog/rss.xml | Frontier Lab |

Keyword filter list (case-insensitive substring match against title +
snippet): `orchestration, pipeline, latency, inference, scaling, agent,
vector database, embedding, self-hosted, serverless, compute, api update`.

## Data flow

1. **06:00 daily cron** (`0 6 * * *`) fires `orion_ingest.sh`.
2. **Idempotency check first**: if `data/research/orion/<today>.md` already
   exists, log `skip` and exit 0. (Natural key: one digest per calendar
   day — this is also the recovery behavior: a crashed mid-run leaves no
   partial digest file, since the file is written once at the end, so a
   re-run just starts over cleanly.)
3. **Fetch via Ren**: `bus.py send` a `deterministic_fetch` message to
   `devops.network_coordinator` with all 8 URLs under `SCRAPE_URLS:`, one
   message covering the whole batch (Ren's own `MAX_SCRAPE_URLS` cap
   already bounds this — 8 is well under it).
4. **Poll for reply**: check Orion's own bus inbox for a message whose
   `thread` matches the sent request's `id`, every ~20s, up to a 10-minute
   timeout (covers Ren's daemon loop + Firecrawl round trip for 8 URLs).
   Timeout or empty reply → log `skip`, exit 0 (retry_safe: tomorrow's cron
   tries fresh; no state to corrupt since nothing was written yet).
5. **Parse** each `=== <url> ===` block Ren returns: extract
   `[title](link)`-shaped markdown links plus surrounding text as the
   snippet. **Known ceiling**: Firecrawl's markdown conversion of an
   RSS/Atom XML document is not guaranteed to preserve full feed structure
   (item description, pubDate) — this is a link/snippet heuristic, not a
   real feed parser. Upgrade path: if this proves too lossy in practice,
   the fix is a Ren-side raw-fetch mode, not a change here.
6. **Filter**: keep items whose title+snippet contains any keyword from
   the list above.
7. **Synthesize**: one batched Hermes call (`os-precision` combo) over all
   surviving items for that run, prompted to return structured JSON per
   item: `takeaway` (1-2 sentences), `integration_relevance` (1-2
   sentences), `platform_relevant` (bool), `platform_rationale` (1 line,
   only when `platform_relevant` is true). Batching keeps this to one
   inference call/run regardless of item count.
8. **Write digest**: `data/research/orion/<date>.md`, one section per
   item — Source Title & URL / Category / Core Technical Takeaway /
   Integration Relevance — in that field order per the original spec.
9. **Propose**: for each `platform_relevant: true` item, `bus.py propose
   --from engineering.orion --project research_synthesis --subject
   "<title>" --body "<platform_rationale>"` — files a Kanban task
   proposal for board review. Advisory only; nothing self-modifies.
10. **Cap**: if filtration yields more than 40 items in one run, keep the
    first 40 encountered (stable feed order) and log `outcome=capped` —
    scale_bound ceiling, not an error.

## Registration (`PROJECT.yaml` addition)

```yaml
  - agent_id: engineering.orion
    name: Orion
    soul: intel/SOUL.md
    memory: intel/MEMORY.md
    learnings: intel/LEARNINGS.md
    capabilities:
      - technical_news_monitoring
      - infra_trend_filtration
      - research_input_synthesis
    boundaries:
      - advisory_only
      - no_autonomous_publication
      - no_direct_network_access   # relay-only via Ren; never fetches directly
    schedule: "0 6 * * *"
    script: /opt/data/agentic-os-root/workspace/scripts/orion_ingest.sh
    idempotency_key: "one digest per calendar day; skip run if data/research/orion/<date>.md exists"
    recovery_behavior: retry_safe
    scale_bound: "8 fixed feed URLs, 1 Ren fetch + 1 Hermes call/run, max 40 digest items/day"
    tools:
      - hermes_plain
    category: business
    division: engineering
    reports_to: engineering.lead
    persona: Orion
    invoke:
      script: /opt/data/agentic-os-root/workspace/scripts/orion_ingest.sh
```

`sync_workspace.py` (nightly, idempotent) picks this up and writes
`department/engineering/engineering.orion.yaml` + patches
`system/manifest.json`. `architecture_audit.py` will check the four
scheduled-agent fields (idempotency_key, recovery_behavior, scale_bound,
learnings-file-exists) — all satisfied above.

## Error handling

- Ren timeout/empty reply → skip, exit 0, no digest written (see step 4).
- Hermes call failure (via `hermes_call_with_retry`, 3 attempts) → same:
  skip, exit 0, nothing written. No partial digest ever lands on disk.
- Malformed per-item JSON from Hermes → drop that item, keep the rest
  (don't fail the whole run over one bad item).

## Testing

`test_orion_ingest.py` — assert-based `__main__`, no framework:
- markdown-link parser against a synthetic Ren-reply block
- keyword filter (positive/negative case)
- idempotency skip (digest file already exists for today → no-op)

## Not doing

- Not installing `agent-reach` or `feedparser` (see "Why this shape").
- Not adding a raw-fetch capability to Ren.
- Not wiring Orion's output automatically into Alex's/James's scripts —
  manual read for now; revisit if the digest proves useful enough to
  justify a direct pipeline hook.
