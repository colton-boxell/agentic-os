# website-leads — TODO

## Goal
Sell quality animated websites to local businesses that have none: scrape,
qualify, pre-build a personalized demo per top lead, hand Colton a call list.

## Validation stage
- [ ] Make 5 calls from the Sherwood Park call list (leads/call_list_2026-07-23.md)
- [ ] Get at least 1 business to say yes to seeing a free demo site

## Automation to build once validation passes
- [ ] Scrape step — Playwright Maps scrape, scheduled, becomes website_leads.scout's script:
- [ ] No-website filter + call-list assembly (deterministic transform)
- [ ] Verification pass (one search per lead, catches ~10% false positives)
- [ ] Demo-site generator (design-dna + GSAP stack, human review before send)

<!-- Manually restored 2026-07-24: Iris's nvidia/nemotron-3-ultra-550b-a55b:free
model was returning 404/429 (provider outage), and iris_plan.py was writing that
raw failure text into TODO.md as if it were real content. Fixed in
system/scripts/iris_plan.py (call_hermes now rejects non-markdown output instead
of writing it). This file is a manual stub from GOALS.md; Iris will regenerate
it properly once the model is back. -->
