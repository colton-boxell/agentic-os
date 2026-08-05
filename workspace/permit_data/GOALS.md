# GOALS — permit_data (Edmonton Permit Feed)

## Goal
Turn the City of Edmonton's open building-permit dataset (free, public, no
paywall, updated near-daily) into a subscription data product. Electrical
permits alone feed `contracting`; the full permit stream — renovation,
mechanical, plumbing, new-build — has buyers `contracting` doesn't serve:
realtors (who's renovating = who's about to sell), movers, home-stagers,
and every trade beyond electrical.

## Current stage: idea
No code yet. This is the direct fix for the "leads are stale / sources are
paywalled" problem: Edmonton's permit portal is fresher and cheaper than any
paid lead vendor. Building the fetch pipeline benefits `contracting`
immediately even before this project has its own paying subscriber.

## The project is "done when"
The permit fetch pipeline runs on a schedule, normalizes permits into a
structured feed, and at least one non-electrical buyer (realtor, mover,
stager, or another trade) is paying for it — per-report or subscription.

## Validation bar
Ship the raw fetch + `contracting`-facing electrical filter first (immediate,
shared benefit). Don't build the multi-buyer product layer until one buyer
outside the trade has said yes to a sample report.

## Automation to build
1. **Fetch step** (build first, benefits `contracting` immediately) — pull
   Edmonton's open permit dataset on a schedule via Ren's deterministic fetch
   lane, normalize to structured records (address, permit type, date, trade).
2. **Filter/route step** — electrical permits → `contracting`'s existing
   pipeline; everything else → this project's buyer segments.
3. **Sample report generator** — one-page PDF/markdown per buyer segment,
   used to pitch before any subscription exists.
4. Billing/pitching is human-only — no agent contacts a buyer.
