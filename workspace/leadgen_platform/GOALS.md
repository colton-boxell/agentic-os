# GOALS — leadgen_platform (White-Label Lead Engine)

## Goal
Repackage the `contracting` lead-gen engine (deterministic fetch, permit/listing
scrape, qualify, score) as a product other trades and other cities can buy —
plumbers, HVAC, roofers in Edmonton first, then other Alberta cities. The hard
part (source discovery, scrape pipeline, scoring) is already solved once;
this project sells it a second, third, and Nth time instead of using it once.

## Current stage: idea
Nothing built yet. `contracting` has to prove itself with a paying electrical
contractor first — this project is what happens to that pipeline once it does.

## The project is "done when"
One non-electrical trade (or one non-Edmonton market) is paying for a
white-labeled version of the lead pipeline, on a retainer or per-lead basis,
run with the same deterministic-fetch discipline as `contracting`.

## Validation bar
Do not build anything until `contracting` has closed one paying contractor.
Then: pitch the *second* vertical using the exact same pipeline before writing
new scrape logic — proves the "engine," not the "one lucky niche."

## Automation to build once the thesis is proven
1. Parameterize `contracting`'s scrape/scoring config by trade + city instead
   of hardcoding electrical/Edmonton.
2. Per-tenant call-list output (same shape as `contracting`'s, one per buyer).
3. Billing/onboarding is human-only — no agent contacts a buyer or sends an
   invoice autonomously.
