# Gym Management Pivot — Design Spec

*2026-08-15. Supersedes the 2026-08-14 "100k reach" strategy in GOAL.md.*

## Why

The 2026-08-14 strategy aimed the OS at a broad, 20-project portfolio
selling digital products and automation to any business, distributed at
scale to 100,000 people. Colton now has domain knowledge (gym environments)
and a warm inbound signal (an acquaintance actively scaling her gym, open to
being a design partner). That's a sharper bet than the broad blast: one
vertical, one real design partner, expand from proven traction instead of
manufacturing traction across a dozen unvalidated lines at once.

## Changes

### 1. GOAL.md strategy rewrite

- Replace the "autonomous engine sells everything to everyone, 100k reach,
  $750 product / 1% conversion = $750k" narrative with: the OS's primary
  business is automation products for gym owners, built and validated
  against a real design partner first.
- Product shape: sequenced wedge → suite.
  - **Wedge**: ops-automation for gyms that already exist (member CRM /
    retention, class scheduling, billing/dunning automation, staff
    scheduling) — built directly against the design partner's gym.
  - **Suite expansion**: growth/marketing automation for gyms (lead-gen,
    social content, referral funnels, trial-to-membership conversion),
    leaning on the OS's existing sales/content agent muscle — built once
    the wedge has proven traction.
  - Which specific wedge ships first is **not decided in this spec** — it
    depends on a conversation with the design partner about her sharpest
    pain point. That's a follow-up brainstorm, not part of this
    restructuring pass.
- `website-leads` (animated-website lead-gen for local businesses) is a
  **parallel, separate stream** — not gym-specific, not folded into the
  gym niche, kept alive because it's mid-validation with a real warm lead
  already in motion.
- Financial milestones: replace the $750k funnel-math target with
  cumulative business revenue toward **$3.1M** (Colton's financially-free
  number), explicitly framed as a floor/marker, not a ceiling — "as much
  as possible" is the actual target. Tier 2/Tier 3 structure (athletic
  investment, trust fund, long horizon) is unchanged; it's still unlocked
  the same way, just against the new revenue path.
- Portfolio table: rewritten to reflect gym_management as primary,
  website-leads as secondary/parallel, research_synthesis as a kept
  digital-product line, everything else in the mothball list below marked
  mothballed with a one-line reason.
- Add a forward note (not an action taken now): once the gym wedge product
  exists, the `sales.*` distribution agents (prospector/scout/campaigns/
  seo) and `research.alex` retarget from broad outreach to gym-owner
  outreach. Their configs are **not touched in this pass** — there's
  nothing to sell them yet.

### 2. Mothball existing business projects

Set `status: deprecated` — the existing convention already used by 9 agents
in `system/manifest.json` (e.g. `trading.counsel`), not a new value — in
each project's `PROJECT.yaml`, plus a one-line reason comment, for:

- `contracting`
- `leadgen_platform`
- `cto_new`
- `micro_saas`
- `permit_data`
- `cashclaw` (already `backburner` → `mothballed`)
- `drafting_gigs`
- `whale_desk`
- `trading`
- `amazon_storefront`
- `code_audit`

Kept active/unchanged: `website-leads`, `research_synthesis`, `sales`
(infra for future gym distribution), plus all infra (`network_coordinator`,
`orchestrator`, `secops`, `scripts`, `system`, `mercurial_dashboard`) and
personal/life-ops directories with no `PROJECT.yaml` (`career`,
`martial_arts`, `education`, `grocery_planning`, `calendar_sync`, `hr`,
`legal`, `executive`, `platform_accounting`) — these are out of scope for a
business-focus cut.

`sync_workspace.py` never overwrites `status` (or any field) for an agent
already present in the manifest — it's additive/never-clobber by design for
existing entries (only brand-new agents get a manifest entry written from
scratch). So `system/manifest.json` — the authoritative registry — must be
edited directly, per agent, for every agent under each mothballed project;
`PROJECT.yaml` is the source-of-truth doc but doesn't propagate status on
its own. Run `sync_workspace.py` afterward anyway (idempotent, safe) to
confirm it makes no unexpected changes.

### 3. New `workspace/gym_management/` project

Skeleton only — no product spec, no autonomous agent, until the design
partner conversation happens:

- `GOALS.md` — modeled on `workspace/trading/GOALS.md`'s structure: goal
  statement (automation products for gyms, wedge-then-suite), current stage
  (`idea` — pre-conversation), "done when" block (wedge identified + design
  partner piloting/paying), and a note that the wedge choice is Colton's
  next real-world step, not something to be filled in speculatively.
- `SOUL.md` — mission/operating principles for this vertical (build for one
  real gym before generalizing; don't build features the design partner
  hasn't asked for), no agent roster yet since there's no agent.
- `PROJECT.yaml` — `status: workspace_only`, matching the
  `mercurial_dashboard` pattern (name + status only, no agents, no
  data_domain until there's something to write).

### 4. GOAL.md portfolio table update

Rewritten to show: `gym_management` (primary, pre-product), `website-leads`
(parallel, validating), `research_synthesis` (kept digital-product line),
mothball list collapsed to one row noting reason ("scope cut 2026-08-15 —
gym niche pivot"), career/trade unchanged (personal income track, as
already stated pre-pivot).

## Out of scope (explicitly not done in this pass)

- Deciding the actual wedge product (needs the design-partner conversation).
- Touching `sales.*` / `research.alex` agent configs or prompts.
- Any code for a gym product — this spec only restructures the OS's
  declared scope and portfolio bookkeeping.
- Deleting mothballed projects' code/data — mothball is a status flip, not
  a removal.

## Testing / verification

- `system/scripts/sync_workspace.py` runs clean (idempotent, no errors)
  after the `PROJECT.yaml` edits.
- `system/manifest.json` reflects `deprecated` status for every agent under
  the mothballed projects. `gym_management` gets no manifest entry at all —
  confirmed `workspace_only` projects (e.g. `mercurial_dashboard`) have
  none; the symlink into `workspace/` from `sync_workspace.py` is the only
  registration.
- GOAL.md reads coherently end-to-end with no leftover references to the
  100k/$750k narrative.
