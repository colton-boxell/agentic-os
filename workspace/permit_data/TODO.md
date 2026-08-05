# permit_data — TODO

## Goal
Fetch Edmonton's open permit dataset once; feed `contracting` electrical
leads that are never stale, and sell the rest to realtors/movers/stagers/
other trades.

## Idea Stage — Build the shared fetch pipeline first
- [x] Confirm City of Edmonton open-data permit endpoint/format (no key needed)
- [x] Build Ren deterministic_fetch pull + normalize step
- [ ] Route electrical permits into contracting's existing lead pipeline
- [ ] Generate one sample report per non-electrical buyer segment (realtor, mover, stager)

## Idea Stage — Validate the product layer
- [ ] Pitch sample report to one non-electrical buyer
- [ ] Get one paying subscriber before building billing/segmentation infra

<!-- Seeded manually 2026-07-24 pending Iris's first TODO.md generation pass for this project. -->
