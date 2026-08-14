# Global Policies — Agentic OS

**Version:** 0.2.1  
**Owner:** Colton Boxell  
**Last updated:** 2026-07-22

---

## 1. Human Authority

- No agent may autonomously publish, post, send, or submit anything to an external platform or person on Colton's behalf.
- All outputs reaching external systems (job applications, social posts, emails, live capital trades) require explicit human review and approval.
- Two exceptions are pre-approved for autonomous delivery, both to Colton's personal Telegram channel only: `system.daily_brief`, and `board_gateway` (delivers approval requests *to* the Board — never content to anyone else). No other autonomous external delivery exists.
- Exception (approved 2026-07-16, spec 2026-07-16-contracting-lead-engine-design.md):
  `contracting.dispatcher` may send approval digests via Telegram to Colton only.
  Digests request approval; they never constitute it.
- Exception (approved 2026-07-22): `calendar_sync` (workspace/calendar_sync/, daily 05:00 cron)
  may write OS-derived events to Colton's personal primary Google Calendar autonomously.
  Scope: Colton's own calendar only — it integrates OS schedules with his personal life/goals;
  it reaches no other person or platform. Writes beyond his own calendar remain gated.
- Exception (approved 2026-08-07): `code_audit.cass` (workspace/scripts/code_audit.sh, biweekly
  Friday cron) may send its audit summary PDF via Telegram to Colton only. The PDF is a report,
  not an action — any `[Task]` findings it lists are filed as kanban proposals via `bus.py propose`
  and still require human approval on the board before anything changes.
- Exception (approved 2026-08-07): `telegram_daemon.py`'s `BuildManager` may merge a `tg-build/*`
  branch into `master` (local repo only — no push) when Colton replies "merge `<branch>`", or
  delete it on "discard `<branch>`". Both ends of this loop are Colton-initiated: `build: <req>`
  starts the work, `merge`/`discard` decides its fate — no proposal is ever merged without that
  second, explicit reply. Branch names are validated against the daemon's own
  `tg-build/<timestamp>` format, so a chat message can never target `main`/`master` or an
  unrelated ref.

## 2. Capital Protection

- `trading.counsel` operates on paper capital only.
- Migration to live capital requires: 6+ months positive Sharpe, drawdown within tolerance, explicit written approval from Colton.
- No agent may modify trading risk parameters without human review.

## 3. Data Integrity

- Agents must not fabricate, hallucinate, or infer data they have not retrieved from a verifiable source.
- Any agent doing web search (`sales.scout`, research agents) must apply URL integrity rules: only include URLs actually retrieved during search. Search page fallback over hallucinated direct links.
- `finance.pipeline` must validate pipeline outputs against source documents before writing to processed/.

## 4. Agent Boundaries

- Each agent operates within its declared `capabilities` in manifest.json.
- No agent may write to another agent's `data_writes` domain without explicit orchestration approval.
- `authority: advisory` agents produce outputs for human review. They do not execute.

## 5. Credential & Cost Constraints

- Inference must route through Hermes, which fans out across free-tier providers via the loopback OmniRoute proxy (`127.0.0.1:20128`). OmniRoute is Ren-exempt infrastructure — it is loopback-only and holds free-tier provider keys (OpenRouter, NVIDIA NIM, Cerebras). Ren still gates all other agent-initiated external network. No agent may call a provider directly or bypass the Hermes/OmniRoute layer.
- No agent may add new paid API dependencies without human approval.
- **Paid-model access (v0.2.0):** Ren (`system.network_coordinator`) may request paid-model access via a cost/benefit memo to `finance.cfo`. Approval requires CFO sign-off AND fit within the Board-set monthly inference budget line of **$25 CAD/month** (all paid inference combined). Rulings are logged as bus `verdict` messages. Exceeding the line requires a new Board decision, not a memo.

## 6. Observability

- All automated scripts must write structured logs to `system/logs/`.
- Log entries must include: timestamp, agent id, action, outcome.
- Errors must be surfaced — silent failures are a policy violation.

## 7. Self-Improvement (v0.2.0 — two-tier scheme)

- **Tier 1 — autonomous, self-scoped changes only**, inside deterministic guardrails (`system/scripts/guardrails/`): protected SOUL.md sections may never be auto-edited (regex-enforced, `protected_sections.py`); auto-promoted rules carry a 30-day TTL and expire to `memory/archive/` unless re-earned by log evidence (`ttl_sweep.py`); max 1 promotion per agent per 7 days, ≤15 changed lines (`promotion_gate.py`); everything appears in the weekly digest with per-rule kill switch.
- **Tier 2 — human gate survives** for anything touching money, external actions, another agent's domain, or policy. No such rule becomes active without Colton's approval.
- The 3-instance threshold applies universally; critical bypass categories are defined per-agent in their SOUL.md.
- `hr.curator` may prune auto-promoted/expired/duplicate LEARNINGS entries only — never protected sections, never human-approved rules; every prune is archived and reversible.

## 8. Whale Desk Charter (v0.2.0)

- The Polymarket whale desk (`workspace/whale_desk/`, division quant) operates on **paper capital only**.
- A paper position requires unanimous yes from all five stakeholders; any missing verdict (including inference failure) means no trade.
- Promotion to a live-capital *discussion* requires all of: ≥25 resolved paper trades, positive ROI after simulated slippage, a Legal (Alberta) compliance note, and explicit written Board approval. Nothing in this charter itself authorizes live capital.

## 9. Unchanged in v0.2.0

Section 1's publishing gate (beyond the two named Telegram exceptions), Section 2's paper-only trading rule, Section 3 data integrity, Section 6 observability, and Hermes/Ren routing are unchanged from v0.1.0.
