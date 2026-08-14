# permit_data — Project Soul

## Identity

**Project Name:** permit_data
**Mission:** Fetch Edmonton's open building-permit dataset once, route the electrical slice into `contracting`, and sell the rest — renovation, mechanical, plumbing, new-build — to buyers who care who's building right now: realtors, movers, stagers, and other trades.
**Stage:** Idea. Fetch pipeline is the first build (dual-benefit: fixes `contracting`'s stale-lead problem immediately); the multi-buyer product layer waits for one paying non-electrical buyer.

---

## Vision

The paywalled lead vendors Colton hit a wall on are reselling data that's
already public. Edmonton publishes permits directly — free, no key, fresher
than any paid aggregator because it's the source. One fetch pipeline, two
outputs: `contracting` gets electrical leads that are never stale, and this
project resells the other 80% of the dataset to buyers who were never going
to be `contracting`'s customers anyway.

---

<!-- PROTECTED -->
## Operating Principles

1. **Free source, no paywall dependency.** This project exists specifically
   because the paid lead vendors are a dead end — never add a paid data
   source back in without explicit approval.
2. **Shared pipeline, not a fork of `contracting`.** The fetch/normalize step
   is built once and both projects consume it.
3. **Governed-autonomous outreach, subscription/billing stays human.**
   Sample-report outreach may be sent autonomously via `sales.campaigns`/
   SecOps once `consent_basis` is set on the request (v0.3.0). Subscription
   signup, billing, and segmentation deals remain human-only — Tier B,
   unchanged.
4. **Validate the non-electrical buyer before building the subscription
   product.** The fetch pipeline ships regardless (it helps `contracting`),
   but billing/segmentation infrastructure waits for a yes.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `permit_data.scout` | Rosa Delgado | Permit fetch, normalization, buyer-segment routing | Advisory, no schedule (idea stage) |

---

## Data Flow

```
City of Edmonton open permit dataset (public, free)
  → Ren deterministic_fetch, scheduled
  → workspace/permit_data/data/permits_<date>.json   (normalized)
  → electrical permits → workspace/contracting/leads/
  → all other permits  → workspace/permit_data/reports/<segment>_<date>.md
  → Colton pitches sample report → buyer says yes → subscription
```
