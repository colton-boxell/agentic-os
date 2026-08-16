# Gym Management Pivot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Narrow the Agentic OS's declared business scope from a broad 20-project digital-product portfolio to a single vertical — automation products for gym owners — while keeping `website-leads` and `research_synthesis` alive in parallel, mothballing everything else business-category, and standing up an empty `gym_management` project skeleton.

**Architecture:** Pure documentation/config restructuring — no application code, no tests in the pytest sense. Three sequential tasks: (1) rewrite `GOAL.md`'s strategy narrative, (2) flip status to `deprecated` for 11 mothballed projects in both their `PROJECT.yaml` and `system/manifest.json` (the manifest never auto-syncs status for existing agents, so it needs direct edits), (3) create the `gym_management` skeleton following the existing `mercurial_dashboard` no-agent pattern. Verification is grep/`python3 -c` checks against the edited files plus a clean idempotent run of `system/scripts/sync_workspace.py`.

**Tech Stack:** Markdown, YAML, JSON. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-08-15-gym-management-pivot-design.md`

## Global Constraints

- Mothball = status flip only. Never delete code, data, or directories for the 11 mothballed projects.
- `sales.*` and `research.alex` agent configs are **not touched** in this plan — no product exists yet to sell.
- `gym_management` gets **no PROJECT.yaml agent entry and no manifest entry** — `status: workspace_only`, matching `workspace/mercurial_dashboard/PROJECT.yaml` exactly.
- Use `status: deprecated` (existing manifest convention — 9 prior agents already use it), never a new status string.
- `career`, `martial_arts`, `education`, `grocery_planning`, `calendar_sync`, `hr`, `legal`, `executive`, `platform_accounting`, `network_coordinator`, `orchestrator`, `secops`, `scripts`, `system` are out of scope — do not edit them.

---

### Task 1: Rewrite GOAL.md strategy

**Files:**
- Modify: `GOAL.md` (four sections: `## The Strategy`, the Tier 1 business-income bullet under `## Financial Milestones`, the `## The OS's Role` table, `## Current Priorities`)

**Interfaces:**
- Consumes: nothing (pure doc edit)
- Produces: the strategy narrative Task 2 and Task 3 reference by name (`gym_management`, the mothball list, `website-leads`, `research_synthesis`)

- [ ] **Step 1: Replace the `## The Strategy` section**

Find the section starting `## The Strategy (revised 2026-08-14 — supersedes the 2026-07-11 trade-first plan)` and ending right before `## Financial Milestones`. Replace the entire section (heading included) with:

```markdown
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
```

- [ ] **Step 2: Replace the Tier 1 business-income bullet**

Find, under `### Tier 1 — The Unlock *(active target)*`, the bullet starting `- **Business income target:** 100,000 people reached...` (it runs through `...claimed as business income.`). Replace it with:

```markdown
- **Business income target:** cumulative business revenue toward **$3.1M** —
  Colton's financially-free number — treated as a floor, not a ceiling:
  "as much as possible" is the actual target. No funnel-math formula behind
  it yet; the gym vertical's own pricing and volume math replaces that once
  the wedge product is defined. Tracked in
  `data/finance/revenue_ledger.csv` (stream taxonomy + an `allocation`
  field: `trading_reinvest | lifestyle | estate_trust | retained`), claimed
  as business income.
```

Leave the `**Personal income:**` and `**Asset:**` bullets directly below it unchanged.

- [ ] **Step 3: Replace the OS's Role table**

Find the table under `## The OS's Role` (starts with `| Stream | Agent(s) | Status | Role |`, ends right before `**Vera's role:**`). Replace the table rows (keep the header) with:

```markdown
| Stream | Agent(s) | Status | Role |
|---|---|---|---|
| Gym management automation | gym_management (not yet registered — pre-product) | Primary — pre-product | Wedge-then-suite automation products for gym owners, built against a design-partner gym |
| Website lead-gen for local biz | website_leads.scout | Parallel — validating | Animated demo sites for no-website local businesses; independent of the gym niche |
| Digital products | research_synthesis (Victoria, James, Sophia, Alex, Dana), Starter Kit, exam-generator infra | Active | Chinook Brief and related products, kept as an existing revenue line |
| Distribution engine (future) | sales.scout/prospector/campaigns/seo, research.alex | Idle — retargets to gym-owner outreach once the wedge product exists | Not touched in this pass; broad-outreach configs stay as-is until there's something gym-specific to sell |
| Career (trade) | Jordan, Priya, Marcus, Dana, Sam | Active — Red Seal sprint | Colton's personal income, separate from business income |
| Mothballed (2026-08-15 scope cut) | contracting, leadgen_platform, cto_new, micro_saas, permit_data, cashclaw, drafting_gigs, whale_desk, trading, amazon_storefront, code_audit | Deprecated | Broad-portfolio lines superseded by the gym-niche focus; not deleted |
```

- [ ] **Step 4: Replace Current Priorities**

Find `## Current Priorities` through the end of the file (last bullet is `- Network+ exam prep, Q3 2026 target` followed by the `**Trading**` line). Replace everything from `## Current Priorities` to the end of the file with:

```markdown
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
existing paper-only automation may continue running under its own schedule
until explicitly killed.
```

- [ ] **Step 5: Verify**

Run: `grep -c "100,000 people\|750,000\|\\$750" GOAL.md`
Expected: `0` (old funnel-math language fully removed)

Run: `grep -c "3.1M" GOAL.md`
Expected: `1` or more

- [ ] **Step 6: Commit**

```bash
git add GOAL.md
git commit -m "docs(goal): pivot strategy to gym-management niche, revenue target to \$3.1M"
```

---

### Task 2: Mothball 11 business projects

**Files:**
- Modify: `workspace/contracting/PROJECT.yaml`, `workspace/leadgen_platform/PROJECT.yaml`, `workspace/cto_new/PROJECT.yaml`, `workspace/micro_saas/PROJECT.yaml`, `workspace/permit_data/PROJECT.yaml`, `workspace/cashclaw/PROJECT.yaml`, `workspace/drafting_gigs/PROJECT.yaml`, `workspace/whale_desk/PROJECT.yaml`, `workspace/trading/PROJECT.yaml`, `workspace/amazon_storefront/PROJECT.yaml`, `workspace/code_audit/PROJECT.yaml`
- Modify: `system/manifest.json`

**Interfaces:**
- Consumes: the mothball list from Task 1 Step 1/3 (must match exactly)
- Produces: nothing consumed by Task 3

**Context:** Checked against the live manifest before writing this plan. `contracting.*` and `trading.*` agents are **already** `status: deprecated` in `system/manifest.json` (prior mothballing left `PROJECT.yaml` undocumented — sync never wrote it back). Every other project below is `active` in the manifest and needs a real status flip. `sync_workspace.py` is additive/never-clobber for existing manifest entries, so `PROJECT.yaml` edits alone will **not** update the manifest — both files need direct edits.

- [ ] **Step 1: Edit PROJECT.yaml status for each project**

For each of the 11 files, set `status: deprecated`:

- `workspace/leadgen_platform/PROJECT.yaml`, `workspace/cto_new/PROJECT.yaml`, `workspace/micro_saas/PROJECT.yaml`, `workspace/permit_data/PROJECT.yaml`, `workspace/cashclaw/PROJECT.yaml`, `workspace/drafting_gigs/PROJECT.yaml`, `workspace/amazon_storefront/PROJECT.yaml`, `workspace/code_audit/PROJECT.yaml` — each has a single top-level `agent_id:` line; find the existing `status: active` line (or add `status: deprecated` immediately after `agent_id:` if no status line exists) and set it to `status: deprecated`. Add a one-line comment directly above it: `# mothballed 2026-08-15 — gym niche pivot, see docs/superpowers/specs/2026-08-15-gym-management-pivot-design.md`.

- `workspace/contracting/PROJECT.yaml` — multi-agent variant, three `status: active` lines (one per agent: `contracting.scanner`, `contracting.dispatcher`, `contracting.rainmaker`). Change all three to `status: deprecated` (documentation catch-up — manifest already shows deprecated for these). Add the same one-line comment above the top-level `agents:` key.

- `workspace/whale_desk/PROJECT.yaml` — multi-agent variant, 5 agents (`whale_desk.base_rate`, `whale_desk.liquidity`, `whale_desk.resolution`, `whale_desk.thesis`, `whale_desk.advocate`), currently no per-agent `status:` field. Add `status: deprecated` as a new line directly after each agent's `persona:` line. Add the one-line mothball comment above the top-level `agents:` key.

- `workspace/trading/PROJECT.yaml` — multi-agent variant, 6 agents (`trading.counsel`, `trading.quant`, `trading.risk`, `trading.intel`, `trading.scanner`, `trading.strategies`), currently no per-agent `status:` field. Add `status: deprecated` as a new line directly after each agent's `persona:` line (documentation catch-up — manifest already shows deprecated for these). Add the one-line mothball comment above the top-level `agents:` key.

- [ ] **Step 2: Patch system/manifest.json directly**

Edit `system/manifest.json`, setting `"status": "deprecated"` for these agent keys (all currently `"active"` — verified against the live manifest before writing this plan):

```
leadgen_platform.scout
cto_new
micro_saas.scout
permit_data.scout
cashclaw.scout
drafting_gigs.scout
whale_desk.base_rate
whale_desk.liquidity
whale_desk.resolution
whale_desk.thesis
whale_desk.advocate
storefront.scout
code_audit.cass
```

Use `Edit` on the file directly (find each agent's block by its `"status": "active"` line near the matching name/role context) rather than a script — 13 targeted edits in one JSON file. Do not touch `contracting.*` or `trading.*` manifest entries — they're already `deprecated`.

- [ ] **Step 3: Verify manifest**

Run:
```bash
python3 -c "
import json
m = json.load(open('system/manifest.json'))
ids = ['leadgen_platform.scout','cto_new','micro_saas.scout','permit_data.scout','cashclaw.scout','drafting_gigs.scout','whale_desk.base_rate','whale_desk.liquidity','whale_desk.resolution','whale_desk.thesis','whale_desk.advocate','storefront.scout','code_audit.cass','contracting.scanner','contracting.dispatcher','contracting.rainmaker','trading.counsel','trading.quant','trading.risk','trading.intel','trading.scanner','trading.strategies']
bad = [i for i in ids if m['agents'].get(i, {}).get('status') != 'deprecated']
print('FAIL, not deprecated:', bad) if bad else print('PASS, all 22 agents deprecated')
"
```
Expected: `PASS, all 22 agents deprecated`

- [ ] **Step 4: Run sync_workspace.py to confirm no breakage**

Run: `python3 system/scripts/sync_workspace.py`
Expected: exits cleanly, no errors logged, `system/manifest.json` still valid JSON (re-run the Step 3 check afterward to confirm nothing reverted).

- [ ] **Step 5: Commit**

```bash
git add workspace/contracting/PROJECT.yaml workspace/leadgen_platform/PROJECT.yaml \
  workspace/cto_new/PROJECT.yaml workspace/micro_saas/PROJECT.yaml \
  workspace/permit_data/PROJECT.yaml workspace/cashclaw/PROJECT.yaml \
  workspace/drafting_gigs/PROJECT.yaml workspace/whale_desk/PROJECT.yaml \
  workspace/trading/PROJECT.yaml workspace/amazon_storefront/PROJECT.yaml \
  workspace/code_audit/PROJECT.yaml system/manifest.json
git commit -m "chore(scope): mothball 11 business projects for gym-niche pivot"
```

---

### Task 3: Create gym_management project skeleton

**Files:**
- Create: `workspace/gym_management/GOALS.md`
- Create: `workspace/gym_management/SOUL.md`
- Create: `workspace/gym_management/PROJECT.yaml`

**Interfaces:**
- Consumes: the strategy language from Task 1 (wedge/suite framing, design-partner framing)
- Produces: nothing (terminal task — no agent, no automation)

- [ ] **Step 1: Create GOALS.md**

Create `workspace/gym_management/GOALS.md`:

```markdown
# GOALS — gym_management (Gym Automation Products)

## Goal
Build and sell automation products to gym owners, starting with one real
design partner — an acquaintance actively scaling her gym — instead of a
speculative broad-market build. Sequence: an ops-automation wedge for her
gym specifically, then (once proven) a growth/marketing automation suite
for the wider gym market, leaning on the OS's existing sales/content agent
infrastructure.

## Current stage: idea
No product decided yet. This project is a skeleton — no agent, no
automation — until Colton has talked to the design partner about her
sharpest operational pain point. That conversation is a real-world step,
not something to be filled in speculatively here.

Candidate wedge areas (from `docs/superpowers/specs/2026-08-15-gym-management-pivot-design.md`,
not a decision): member CRM / retention, class scheduling, billing/dunning
automation, staff scheduling.

Candidate suite areas (post-wedge, not decided): lead-gen, social content,
referral funnels, trial-to-membership conversion automation.

## The project is "done when"
The wedge product is identified from the design-partner conversation, built,
and she is piloting or paying for it. Only then does this project graduate
from `workspace_only` to a registered agent with its own `PROJECT.yaml`
agent block, schedule, and data domain.

## Validation bar
One real gym (the design partner's) using the wedge product. No suite work
starts until the wedge has proven it solves a real problem she'll pay for
or keep using.
```

- [ ] **Step 2: Create SOUL.md**

Create `workspace/gym_management/SOUL.md`:

```markdown
# Gym Management Automation — Project Soul

## Identity

**Project Name:** gym_management
**Mission:** Build automation products for gym owners, proven against one
real design partner before generalizing to the wider gym market.
**Stage:** Idea. No agent registered yet — see `GOALS.md` for the
"done when" gate that promotes this out of `workspace_only`.

---

## Vision

Prove the model on one gym, not a market. Colton's domain knowledge from
gym environments plus a real, willing design partner is a sharper bet than
building generic gym software speculatively. The wedge product exists to
solve her actual operational pain — not a guessed-at persona's.

---

<!-- PROTECTED -->
## Operating Principles

1. **One gym before the market.** Nothing ships as a general product until
   it has proven itself solving a real problem for the design partner's gym.
2. **Wedge before suite.** Ops-automation first (the pain that already
   exists inside her gym today); growth/marketing automation only after the
   wedge has earned trust and proven usage.
3. **Don't build what she hasn't asked for.** Domain knowledge informs
   hypotheses; her actual workflow and pain points decide scope.
4. **No autonomous outreach until there's a product.** `sales.*` and
   `research.alex` stay untouched until the wedge exists — see
   `GOAL.md`'s distribution-engine note.
<!-- /PROTECTED -->

---

## Agent Roster

None yet. This project is `workspace_only` per `PROJECT.yaml` — no agent is
registered until the wedge product is chosen (see `GOALS.md`).
```

- [ ] **Step 3: Create PROJECT.yaml**

Create `workspace/gym_management/PROJECT.yaml`, following the `mercurial_dashboard` no-agent pattern exactly:

```yaml
# Gym Management — automation products for gym owners.
# Workspace-only: no product decided yet, no agent registered. See
# GOALS.md for the "done when" gate that promotes this out of
# workspace_only, and
# docs/superpowers/specs/2026-08-15-gym-management-pivot-design.md for why
# this project exists.

name: gym_management

status: workspace_only
```

- [ ] **Step 4: Run sync_workspace.py**

Run: `python3 system/scripts/sync_workspace.py`
Expected: exits cleanly; `workspace/gym_management` picked up as a symlinked/registered workspace-only project (matching how `mercurial_dashboard` is handled — confirm by checking the sync log output mentions `gym_management`, and confirm no new key was added to `system/manifest.json`'s `agents` map for it):

```bash
grep -c "gym_management" system/manifest.json
```
Expected: `0` (no manifest entry, same as `mercurial_dashboard`)

- [ ] **Step 5: Commit**

```bash
git add workspace/gym_management/GOALS.md workspace/gym_management/SOUL.md workspace/gym_management/PROJECT.yaml
git commit -m "feat(gym_management): create project skeleton for gym-niche pivot"
```
