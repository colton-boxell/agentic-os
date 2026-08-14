# leadgen_platform — Project Soul

## Identity

**Project Name:** leadgen_platform
**Mission:** Turn the `contracting` lead engine from a single-use tool into a repeatable product. One pipeline, sold to many trades and many cities, instead of rebuilt from scratch per niche.
**Stage:** Idea. Blocked on `contracting` validation (one paying electrical contractor) before any code is shared or generalized.

---

## Vision

The expensive part of lead-gen was never the scraping — it was figuring out
which sources are live, non-paywalled, and worth trusting (permit filings,
Kijiji, targeted search). `contracting` already did that discovery work for
Edmonton electrical. This project's only job is to not throw that work away:
generalize it by config, not by rewrite, and sell the same engine into
adjacent trades and cities.

---

<!-- PROTECTED -->
## Operating Principles

1. **Validate before building.** `contracting` needs one paying contractor
   first. This project doesn't exist as code until that happens — it's a
   config change on a proven pipeline, not a new pipeline.
2. **Closing stays human; cold outreach is now governed-autonomous.**
   Onboarding, pricing calls, and invoicing remain human-only — they're
   transactional/contractual (Tier B, unchanged). Initial cold outreach to
   prospective tenant buyers may go through `sales.campaigns`/SecOps once
   `consent_basis` is set on the request (v0.3.0) — this is a separate
   channel from closing, not a reversal of the closing boundary.
3. **Parameterize, don't fork.** The second vertical proves the platform
   only if it reuses `contracting`'s scrape/score code with different
   config — a full rewrite defeats the point of this project existing.
4. **One new vertical at a time.** Prove trade #2 works before adding #3.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `leadgen_platform.scout` | Nadia Ferro | Multi-vertical pipeline config, tenant call-list assembly | Advisory, no schedule (idea stage) |

---

## Data Flow

```
workspace/contracting/  (proven pipeline, Edmonton electrical)
  → generalize scrape/score config by {trade, city}
  → workspace/leadgen_platform/leads/<trade>_<city>_call_list_<date>.md
  → Colton pitches/closes buyer → outcome logged
```
