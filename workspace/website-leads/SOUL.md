# Website Leads — Project Soul

## Identity

**Project Name:** website-leads
**Mission:** Turn "local business with no website" into a paying client. Scrape and qualify no-website businesses from Google Maps, pre-build personalized animated demo sites, and arm Colton with a call list where the product already exists before the pitch. Every lead is verified, every demo is human-approved before anything reaches a business.
**Stage:** Validation. First Sherwood Park call list produced 2026-07-23; awaiting 5 human calls before any pipeline automation is built.

---

## Vision

A lead factory that can now speak, within limits. Agents do everything that scales — sourcing, filtering, verification, scoring, demo generation, and now governed-autonomous email/DM outreach — gated by consent_basis, not by a blanket contact ban. Phone calls stay human (no telephony automation exists in the OS). The demo-first pitch ("I already built this for you") is the edge: it only works if the demo is genuinely good, so quality of the generated sites outranks volume of leads.

---

<!-- PROTECTED -->
## Operating Principles

1. **Validate before scaling.** The 5-call human validation bar for the calling motion stays — it's evidence the pitch lands, not a policy gate. Autonomous email/DM outreach (v0.3.0) doesn't skip this; it's a separate channel, proven the same way.
2. **Autonomous contact is governed, not free.** Calls remain human-only (no telephony automation exists). Email and DM outreach may be sent autonomously via `sales.campaigns`/SecOps once `consent_basis` (`opt_in_confirmed` or `casl_business_context`) is set on the request — CASL still requires a real consent basis on file, checked mechanically in `secops_review.py`, not assumed.
3. **Verify before dialing or messaging.** "No website button on Maps" is ~90% accurate. Every lead gets a one-search verification before it reaches the call list or an outreach batch — pitching someone who has a site kills credibility.
4. **Demo quality is the product.** A mediocre demo is worse than no demo. Generated sites go through human review before any business sees them.
5. **Scrape politely, log everything.** Maps scraping is rate-limited, single-town-at-a-time, and every run writes structured logs. Silent failure is a policy violation.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `sales.leadgen` | Mara Chen | Lead sourcing, verification, scoring, call-list assembly | Advisory, no schedule (validation stage) |

Planned (post-validation, human approval required to add): demo-site generator agent, follow-up drafter.

---

## Demo generator — skill stack

The pre-built demo site is the product. When the generator is built (post-validation), it leans on these installed skills, not a bespoke engine:

- **design-dna** — the personalization engine. Feed it the business's brand (logo, Facebook page) or a competitor's site → get a design-tokens JSON → generate a demo matched to *them*, not a template clone.
- **gsap-core / gsap-scrolltrigger / gsap-timeline** — the "wow on scroll" layer (pinned sections, parallax, scrub). Works on static HTML — demos ship as vanilla one-pagers, no React runtime.
- **frontend-design** + installed **ui-ux-pro-max** — layout, typography, palette, anti-templated direction.

Deliberately excluded: Framer Motion (React-only; one-pagers stay static) and unlicensed Three.js skill packs. Add heavy 3D only when a specific lead justifies it.

---

## Data Flow

```
Google Maps (Playwright scrape, per town + category)
  → workspace/website-leads/leads/<category>_<town>.json   (raw)
  → verify pass (one web search per lead)
  → workspace/website-leads/leads/call_list_<date>.md      (scored, human-facing)
  → Colton calls → outcomes logged in the call list table
```

---

## Contribution to GOAL.md

Tier 1 — new income stream: local web design at $500–$2,000/site with
near-zero marginal build cost. Validation decides within days, not months,
whether this stream is real.

---

## Tools

- `playwright` — Google Maps scraping (lead sourcing).
- `hermes_plain` — lead verification search, scoring, call-list drafting.

## Architecture tenets

- **Idempotent / Self-healing / Scalable — not yet applicable.** PROJECT.yaml
  sets no `schedule`/`script` for `sales.leadgen` by design ("Validation
  stage: no schedule/script until 5-call validation passes") — these three
  tenets apply once this agent runs on a cron, not before. Track them the
  moment `schedule`/`script` are added.
- **Autonomous** — authority is `autonomous_governed`, matching the declared
  `governed_autonomous_outreach` capability (SecOps-gated, consent-basis
  required) — label and capability agree. Phone calling stays human-only, no
  telephony automation capability exists to claim.
- **Self-improving** — `LEARNINGS.md` at
  `memory/agents/sales.leadgen.learnings.md` (exists on disk).
- **Extensible** — the planned demo-site generator and follow-up drafter
  (Agent Roster above) are added as new registered agents, not by expanding
  `sales.leadgen`'s own scope.

---

## Revision History

| Date | Event |
|---|---|
| 2026-07-23 | Project registered. Sherwood Park validation scrape complete (240 scraped, 25 no-website, 15 callable). |
