# TODO — Portfolio priorities (rewritten 2026-08-18)

Goal of this deployment: wealth creation and lifestyle optimization. This file
ranks what to build, what to pause, and what to fix. Re-derived from GOAL.md
north star and filesystem state.

## Goal

$3.1M cumulative revenue across three streams tracked in
`data/finance/revenue_ledger.csv` (taxonomy in
`workspace/platform_accounting/scripts/ledger.py`), reported via
`workspace/platform_accounting` weekly cron `finance.pipeline` (Sun 18:30).

| Stream | Canonical id | Workspace | Stage |
|---|---|---|---|
| Website building | `website_leads` | `workspace/website-leads` | Validating — animated demo sites for no-website local businesses |
| Gym management automation | `gym_management` | `workspace/gym_management` | Pre-product — wedge-then-suite against design-partner gym |
| Digital research products | `products` | `workspace/research_synthesis` + `workspace/chinook_site` | Earning — Chinook Brief, Starter Kit; distribution pipe now live (site + daily posts + autonomous publish, since 2026-08-22/26) — referral-sessions gate (Sequencing 3) not yet independently re-measured post-launch |

Content engine: one shared pipe `Orion (ingest) → drafts pool → human review → Postiz → one connected channel`. Cadence funnel: Daily (reach) → Weekly (trust, unlocks at 30d GA4 referral ≠ 0 + 14 consecutive daily) → Monthly (paid artifact, unlocks at weekly click-through to product). Ceiling: daily only, ≤1 post/day, free-tier models only (monthly Chinook Brief authorized to escalate to paid `claude -p`).

Sequencing gates (in order):
1. Orion runs on schedule with non-empty log
2. One allowlisted Postiz channel connected, one post shipped end-to-end
3. GA4 30-day referral sessions non-zero (site + daily line shipped 2026-08-22 as referral destination; weekly/monthly gated via `content_gates.json`)
4. Gym stream advertises nothing until design-partner picks wedge and `gym_management` promotes from `workspace_only`

Six architecture tenets (mechanically checked in `ARCHITECTURE.md` / `system/scripts/architecture_audit.py`):
1. Idempotent — every scheduled write path states rerun safety
2. Self-healing — every scheduled process states mid-crash behavior
3. Autonomous — agent authority matches declared capability
4. Scalable — every scheduled loop states its ceiling
5. Self-improving — every agent has real `LEARNINGS.md`
6. Extensible — new capability via project registration, not shared code edits

Standing constraints: free-tier (`:free`) models only (monthly Chinook Brief excepted); advisory agents default; human approval for external actions (except `executive.chief_of_staff` → Telegram); no fabrication; content cadence expands only on measured signal; 90+ days at $0 revenue → written re-decision.

<<<HUMAN_LOCKED_BLOCK_1>>>

## Autonomy checklist

| Item | Status | Fact |
|---|---|---|
| Orion runs on schedule with non-empty log | ✓ | Daily digests since 2026-08-19 |
| One Postiz channel connected, one post shipped end-to-end | ✓ | LinkedIn + Bluesky, autonomous Vera pickup proven 2026-08-26 |
| GA4 30-day referral sessions non-zero | ✗ | GA4 shows 10 sessions, 100% direct, $0 sales; site live 2026-08-22 but referral still zero |
| Gym stream: design-partner wedge chosen, project promoted from `workspace_only` | ✗ | `gym_management`: 0 agents, 0 wired, `workspace_only` skeleton |
| Revenue ledger per stream (P&L rows per stream/month) | ✗ | `stream_ledger.csv` location defined but file missing; finance pipeline runs weekly but no per-stream P&L |
| All 6 architecture tenets mechanically audited | ✗ | `architecture_audit.py` exists but no recent run logged; gaps logged to `system/logs/architecture_gaps.jsonl` |
| Every registered agent has real `LEARNINGS.md` | ✗ | 15 agents reviewed; all promotable entry lists empty |
| Free-tier inference only, via Hermes/OmniRoute | ✓ | Config shows OpenRouter free tier (Nemotron-3-Ultra) |
| Human approval gate for external actions | ✓ | `secops_review.py` + `action_allowlist.yaml` governs; only `executive.chief_of_staff` → Telegram exempt |

<<<HUMAN_LOCKED_BLOCK_2>>>

## Next actions (ordered path to end-to-end autonomy)

### 1. Orion + Postiz + GA4 referral (unlocks content cadence)
- [x] Verify Orion ingest runs on schedule; ensure non-empty daily digest log exists — confirmed 2026-08-19/20/21, three consecutive daily digests
- [x] Connect one allowlisted Postiz channel; ship one post through human-approval path end-to-end — LinkedIn connected + 2 posts `PUBLISHED` 2026-08-21
- [ ] Achieve GA4 30-day referral sessions ≠ 0 (current: 0 referral, 100% direct)
- [ ] `synthesize_batch()` in `workspace/scripts/orion_ingest.py` swallows the real error on Hermes/subprocess failure — logs only `"synthesis failed or returned nothing"`, no stderr/exit code/timeout reason. Hit once (2026-08-21 06:12 run, self-resolved on manual re-run — likely a transient free-tier timeout). Not urgent on a single flake, but if it recurs there's no way to diagnose it without a live re-run; log the actual failure detail instead of swallowing it.

### 2. Gym vertical — wedge product discovery and build
- [ ] Talk to design partner; identify sharpest operational pain point (decides wedge: member CRM/retention, class scheduling, billing/dunning, staff scheduling)
- [ ] Register `gym_management` as active project (promote from `workspace_only`), register agent(s)
- [ ] Build wedge against design-partner gym; ship; iterate to proven traction
- Validation bar: design partner actively using wedge and confirming it solves the pain point

### 3. Revenue ledger per stream (measurement layer)
- [ ] Create `/opt/data/agentic-os-root/data/finance/stream_ledger.csv` with columns `month,stream,revenue,cost_estimate,notes`
- [ ] Seed four streams from day one: `career`, `gym_management`, `website_leads`, `research_synthesis`
- [ ] Extend `finance.pipeline` cron to append per-stream P&L rows (manual entries acceptable initially)
- [ ] Vera rule (staging): flag any stream with 90+ days of $0 revenue (requires approval before apply)

### 4. Architecture audit loop
- [ ] Run `system/scripts/architecture_audit.py` on all scheduled paths; log gaps to `system/logs/architecture_gaps.jsonl`
- [ ] Close gaps via `devops.medic` repair loop or surface to human digest

### 5. Agent LEARNINGS.md activation
- [ ] Ensure all 15 registered agents have non-empty promotable entries in `LEARNINGS.md`
- [ ] Wire `devops.medic` to propose promotions from actual runtime evidence

### 6. Research_synthesis — Chinook gate (P2)
- [ ] Execute lead magnet (Paper 1 free) + listing rewrite once
- [ ] End-of-July funnel review: person-branded trade/AI niche pivot or park

### 7. Website-leads validation
- [ ] Complete 5 calls; achieve ≥1 yes to free demo or written post-mortem by 2026-09-30

### 8. Social post pipeline hygiene
- [ ] Disable automated Hermes reviewer calls in `workspace/scripts/social_post_pipeline.sh` (fragile extraction)
- [ ] Manual draft review + copy; drafts pool already works

<<<HUMAN_LOCKED_BLOCK_3>>>

## Blockers

- **GA4 referral = 0** — hard gate; no new cadence, no new product, no site build until non-zero
- **Gym project in `workspace_only`** — no agent registered, no code written, wedge undefined
- **`stream_ledger.csv` missing** — measurement layer incomplete; finance pipeline runs but produces no per-stream P&L
- **Architecture audit not run recently** — tenet gaps unmeasured; `architecture_gaps.jsonl` may be stale
- **All 15 agents show empty promotable LEARNINGS** — self-improving tenet unmet

'Done' at portfolio level = each stream both produces AND measures revenue autonomously.

<<<HUMAN_LOCKED_BLOCK_4>>>
