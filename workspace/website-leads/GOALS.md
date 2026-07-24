# GOALS — website-leads (Scout)

## Goal
Sell quality animated websites to local businesses that have none: scrape
Google Maps for no-website businesses in the Edmonton corridor, qualify and
rank them, pre-build a personalized animated demo site per top lead, and hand
Colton a call list where the demo already exists before the phone rings.
Agents run the factory; the human runs the calls and closes.

## Current stage: validation
First call list (Sherwood Park, 15 leads) is in `leads/call_list_2026-07-23.md`.
Validation passes when 5 calls are made and at least 1 business says yes to
seeing a free demo site. No pipeline automation is built until that happens.

## The project is "done when"
Validation has passed, the lead pipeline (scrape → no-website filter →
verify → score) runs on schedule with structured logs, a demo-site generator
produces a personalized animated one-pager per top lead for human review, and
at least one business has paid for a site delivered through this pipeline.

## Automation to build once the thesis is proven
Triggered by: 5 validation calls made, ≥1 business says yes to a free demo.
Until then, `website_leads.scout` stays advisory with no schedule/script.

1. **Scrape step** — Playwright Maps scrape, per category + town, on a
   schedule (weekly, rotating town). Becomes `website_leads.scout`'s
   `script:` entry in PROJECT.yaml. Writes raw JSON to `leads/` same as the
   manual run.
2. **No-website filter + call-list assembly** — pure data transform (dedupe,
   filter listings with no website button, sort/rank, render the markdown
   table). Deterministic, no inference needed.
3. **Verification pass** — one search per candidate lead to catch the ~10%
   false-positive rate ("no website button" but a site exists elsewhere).
   Inference-bearing, so it routes through Hermes/OmniRoute like other
   agents, not a raw API call.
4. **Demo-site generator** — the biggest lever, built last: personalized
   animated one-pager per top lead using the `design-dna` + GSAP skill stack
   (see SOUL.md). Output goes to human review before any business sees it —
   never auto-sent (hard invariant).

Explicitly NOT automated: calendar scheduling of call blocks (human's own
time) and the calls/follow-up themselves (human-only, per SOUL.md boundary).
