# GOAL.md — Colton Boxell

*The north star for the Agentic OS and everything it runs.*

---

## The Vision

I want to earn enough to provide completely for a woman who loves me — the kind who dances on the kitchen island while I cook. I want to make the woman who broke my heart jealous beyond comparison. I want a penthouse in Edmonton with a view that earns it. I want to compete seriously in MMA — training, nutrition, and ranking, not just participation. I want to start a trust fund for visually impaired kids who want to compete in sports, because I see at 20/1000 and I know what it costs to believe anyway. I want to open a gym and teach. Eventually I'll retire to Greece on a sailboat. When I die, I want to die alone in the wilderness, in a cave beyond human reach, surrounded by treasure.

The OS exists to build the financial foundation that makes all of this possible.

---

## The Strategy (revised 2026-08-15 — supersedes the 2026-08-14 broad-distribution plan)

The business is automation products for gym owners — one vertical, built and
sold against a real design partner, not a broad blast across the whole
digital-product portfolio.

**Why the change:** Colton has domain knowledge from years in gym
environments, and an acquaintance actively scaling her gym is open to being
a design partner and likely first customer. That's a sharper bet than
manufacturing traction across a dozen unvalidated product lines: prove the
model against one real gym, then expand.

**The mechanism:** wedge, then suite.
- **Wedge** — ops-automation for gyms that already exist: member CRM /
  retention, class scheduling, billing/dunning automation, staff
  scheduling. Built directly against the design partner's gym; which piece
  ships first depends on her sharpest pain point, not decided in advance.
- **Suite** — once the wedge has proven traction, expand into
  growth/marketing automation for gyms (lead-gen, social content, referral
  funnels, trial-to-membership conversion), leaning on the OS's existing
  sales/content agent muscle (`sales.*`, `research.alex`) — retargeted from
  broad outreach to gym-owner outreach once there's a gym product to sell.

**What runs in parallel:** `website-leads` (animated demo sites for
no-website local businesses) is a separate, non-gym stream — kept alive
because it's mid-validation with a real warm lead already in motion, not
folded into the gym niche. `research_synthesis`'s existing digital products
(Chinook Brief, Starter Kit) also continue.

**What doesn't change:** live capital trading still requires the existing
track record and written approval (§2 of global.md, untouched). The
trade/apprenticeship path continues on its own timeline as Colton's
personal income and career, tracked separately from business income.

**What stops:** the broad-portfolio approach — contracting, leadgen_platform,
cto_new, micro_saas, permit_data, cashclaw, drafting_gigs, whale_desk,
trading, amazon_storefront, code_audit — is mothballed (status: deprecated
in the manifest). Not deleted, not a judgment on any one of them
individually — the OS only has attention for one proven vertical plus the
two streams already in flight.

---

## Financial Milestones

### Tier 1 — The Unlock *(active target)*

- **Business income target:** cumulative business revenue toward **$3.1M** —
  Colton's financially-free number — treated as a floor, not a ceiling:
  "as much as possible" is the actual target. No funnel-math formula behind
  it yet; the gym vertical's own pricing and volume math replaces that once
  the wedge product is defined. Tracked in
  `data/finance/revenue_ledger.csv` (stream taxonomy + an `allocation`
  field: `trading_reinvest | lifestyle | estate_trust | retained`), claimed
  as business income.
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

- The OS runs without daily hands-on management; `trading_reinvest`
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

The OS builds the business now, not leverage on top of one. It builds automation
products for gym owners — proven against a real design partner before
generalizing — and keeps two parallel streams running (`website-leads`,
`research_synthesis`) alongside it. Autonomous distribution at scale is a
later phase: it activates once the gym wedge product exists to sell,
governed by the SecOps gate and consent-basis check (`system/policies/global.md`
v0.3.0) when it does.

| Stream | Agent(s) | Status | Role |
|---|---|---|---|
| Gym management automation | gym_management (not yet registered — pre-product) | Primary — pre-product | Wedge-then-suite automation products for gym owners, built against a design-partner gym |
| Website lead-gen for local biz | website_leads.scout | Parallel — validating | Animated demo sites for no-website local businesses; independent of the gym niche |
| Digital products | research_synthesis (Victoria, James, Sophia, Alex, Dana), Starter Kit, exam-generator infra | Active | Chinook Brief and related products, kept as an existing revenue line |
| Distribution engine (future) | sales.scout/prospector/campaigns/seo, research.alex | Idle — retargets to gym-owner outreach once the wedge product exists | Not touched in this pass; broad-outreach configs stay as-is until there's something gym-specific to sell |
| Career (trade) | Jordan, Priya, Marcus, Dana, Sam | Active — Red Seal sprint | Colton's personal income, separate from business income |
| Mothballed (2026-08-15 scope cut) | contracting, leadgen_platform, cto_new, micro_saas, permit_data, cashclaw, drafting_gigs, whale_desk, trading, amazon_storefront, code_audit, trade_consulting | Deprecated | Broad-portfolio lines superseded by the gym-niche focus; not deleted |

Note: status flip alone does not stop cron — `amazon_storefront.sh` and
`code_audit.sh` still fire on their existing schedule until a human removes
those crontab lines.

**Vera's role:** synthesize cross-domain findings weekly, route learnings, diagnose failures, and surface anything that threatens or accelerates the path to Tier 1.

---

## Current Priorities

*Updated: 2026-08-15. This section changes as milestones are hit.*

**Gym vertical — the critical path**
- Talk to the design partner about her gym's sharpest operational pain
  point; that conversation decides the wedge product, not this document
- Once the wedge is chosen, register `gym_management` as an active project
  (currently `workspace_only` — skeleton, no agent) and build it against her
  gym first

**website-leads — continues independently**
- Keep validating per its own "done when" bar (5 calls, ≥1 yes to a free
  demo) — unaffected by the gym pivot

**Career — continues as personal income, not the business plan**
- Red Seal IP exam Jan 2027 — first-sitting pass still non-negotiable
- Network+ exam prep, Q3 2026 target

**Trading** — paper only; §2 unchanged; mothballed for active development,
existing paper-only automation is already unscheduled (no live cron entry);
§2 gate unchanged if it's ever re-scheduled.
