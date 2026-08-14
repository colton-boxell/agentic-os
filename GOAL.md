# GOAL.md — Colton Boxell

*The north star for the Agentic OS and everything it runs.*

---

## The Vision

I want to earn enough to provide completely for a woman who loves me — the kind who dances on the kitchen island while I cook. I want to make the woman who broke my heart jealous beyond comparison. I want a penthouse in Edmonton with a view that earns it. I want to compete seriously in MMA — training, nutrition, and ranking, not just participation. I want to start a trust fund for visually impaired kids who want to compete in sports, because I see at 20/1000 and I know what it costs to believe anyway. I want to open a gym and teach. Eventually I'll retire to Greece on a sailboat. When I die, I want to die alone in the wilderness, in a cave beyond human reach, surrounded by treasure.

The OS exists to build the financial foundation that makes all of this possible.

---

## The Strategy (revised 2026-08-14 — supersedes the 2026-07-11 trade-first plan)

The business is the OS itself: an autonomous engine that builds and sells
automation solutions to businesses and digital products to marketplaces.
Everything else — the trade, the apprenticeship — continues as Colton's
personal income and professional life, but it is no longer the plan the
business is built around.

**Why the change:** the OS itself is the unfair advantage now — orchestration,
agent design, and automation-building are the actual skill being sold, not
just the tooling behind someone else's trade career. Digital streams that were
previously "harvested or parked, not grown" (the Starter Kit, Chinook Brief,
research-production service, exam-generation infrastructure, scraping/lead
tooling, custom agent builds — see `workspace/sales/capabilities.md`) become
the primary sellable inventory, distributed to marketplaces at scale by
autonomous agents rather than one-off manual listings.

**The mechanism:** agents operate governed-autonomously (see
`system/policies/global.md` v0.3.0) — building outreach lists, publishing
content, and contacting prospects without per-action human sign-off, gated by
an automated SecOps review (allowlist + secret scan + payload integrity +
4-reviewer panel) and, for anything reaching a person, a consent-basis check:
either confirmed opt-in (the primary lane — landing pages, lead magnets,
double opt-in email) or CASL's B2B implied-consent carve-out (a parallel,
narrower lane for direct outreach to publicly-published business contacts on
a directly relevant matter). No agent sends anything to a person without one
of those two bases on file — this is mechanical, not discretionary.

**The target:** reach 100,000 people through this engine. At a $750 product
and even a 1% conversion, that is $750,000 — the funnel math that justifies
building real distribution infrastructure (consent capture, email sending,
connected social channels) rather than staying at the scale of a single
Telegram digest to one person, which is what every previous marketing/lead
pipeline in this OS has topped out at.

**What doesn't change:** live capital trading still requires the existing
track record and written approval (§2 of global.md, untouched). New vendor
accounts (an ESP, ad platforms, marketplace seller accounts) are one-time
human-approved steps, not autonomous ones. The trade/apprenticeship path
continues on its own timeline as Colton's personal income and career, tracked
separately from business income.

---

## Financial Milestones

### Tier 1 — The Unlock *(active target)*

- **Business income target:** 100,000 people reached through the autonomous
  distribution engine; a $750 product at even 1% conversion clears $750k.
  Tracked separately from wage income in `data/finance/revenue_ledger.csv`
  (stream taxonomy + an `allocation` field: `trading_reinvest | lifestyle |
  estate_trust | retained`), claimed as business income.
- **Personal income:** the trade/apprenticeship continues on its own
  timeline (Red Seal Jan 2027, journeyman years after) as Colton's separate
  personal income — no longer the business plan, still real income.
- **Asset:** Upgrade current $117k single-bedroom condo → $300k–$500k Edmonton
  penthouse, funded from either income line as it clears.

### Tier 2 — The Athletic Investment *(unlocked by Tier 1)*

- Business income (`lifestyle` allocation) funds real budget for MMA training,
  coaching, nutrition, and competition
- `estate_trust` allocation seeds the trust fund for visually impaired
  athletes — amount defined when Tier 1 is reached; the actual trust vehicle
  is a legal/professional matter, set up by Colton, not automated
- Open a gym — capital requirement and timeline TBD

### Tier 3 — The Long Horizon *(aspirational)*

- The autonomous engine runs without daily hands-on management; `trading_reinvest`
  allocation compounds capital; passive income sufficient to retire to Greece
  on a sailboat
- No fixed number or timeline — the OS compounds toward it without needing a deadline

---

## Life Milestones

1. **The condo** — Penthouse, 2–3 bed, Edmonton, $300k–$500k. View non-negotiable. The first visible proof the plan is working.
2. **The partner** — Provide completely. Kitchen island dancing is the bar. A standard of stability and presence, not a financial transaction.
3. **MMA** — Compete seriously. Training and nutrition budgeted as an investment, not a luxury. Rise through the ranks with real coaching and real preparation.
4. **The trust fund** — For visually impaired athletes who want to compete in sports. Colton sees at 20/1000. This exists because he knows what it costs to believe when the system doesn't account for you.
5. **The gym** — Open it, teach in it. The athletic chapter doesn't end at competing — it ends at building something others can walk into.
6. **Greece** — Sailboat. Long horizon. No number yet. The OS works toward it without needing a deadline.
7. **The wilderness** — A cave. Treasure. Far beyond human reach. The exit, not the goal — but it belongs in writing because it says something true about the kind of life that precedes it.

---

## The OS's Role

The OS is the business now, not leverage on top of one. It builds automation
solutions and digital products, and distributes them autonomously at scale —
governed by the SecOps gate and consent-basis check (`system/policies/global.md`
v0.3.0), not by one-off human-approved listings.

| Stream | Agent(s) | Status | Role |
|---|---|---|---|
| Autonomous distribution engine | sales.scout/prospector/campaigns/seo, research.alex (social) | Reform in progress | Governed-autonomous outreach + content publishing toward the 100k-reach target |
| Digital products | research_synthesis (Victoria, James, Sophia, Alex, Dana), Starter Kit, exam-generator infra | Primary sellable inventory | Products distributed to marketplaces at scale, not harvested/parked |
| Automation solutions for businesses | custom agent builds, contracting/leadgen tooling | Primary sellable inventory | Sold as a service, same distribution engine |
| Career (trade) | Jordan, Priya, Marcus, Dana, Sam | Active — Red Seal sprint | Colton's personal income, separate from business income; no longer the business plan |
| Equity stat arb | Quant, Risk, Intel, Scanner | Paper only, §2 unchanged | Reinvestment destination once business income exists — live deployment still needs its own approval gate |
| Amazon FBA | Storefront Scout | Backburner | Unchanged pending margin math |

**Vera's role:** synthesize cross-domain findings weekly, route learnings, diagnose failures, and surface anything that threatens or accelerates the path to Tier 1.

---

## Current Priorities

*Updated: 2026-08-14. This section changes as milestones are hit.*

**Policy reform — the critical path**
- Activate `system/policies/global.md` v0.3.0: governed-autonomous outreach,
  consent-basis gate, agent boundary updates across the sales/marketing/
  research agents
- `action_allowlist.yaml`, bus schema, and manifest authority updates so the
  SecOps gate actually routes real traffic instead of escalating everything

**Distribution infrastructure — the next build**
- Consent-capture pipeline (landing page → opt-in list) wired to the existing
  Payhip/research_synthesis funnel — the primary, compliant lane
- CASL business-context tagging for the parallel B2B outreach lane
- ESP account + sending domain (SPF/DKIM/DMARC), Postiz OAuth channel
  connections — one-time human-approved steps, then agent-operated
- Revisit Ren's scale constants and the $25/mo inference cap once real
  revenue justifies raising them (Board decision, not silent)

**Career — continues as personal income, not the business plan**
- Red Seal IP exam Jan 2027 — first-sitting pass still non-negotiable, still
  Colton's own priority
- Network+ exam prep, Q3 2026 target

**Trading** — paper only; §2 unchanged; live deployment gate per docs/TODO.md
