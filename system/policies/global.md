# Global Policies — Agentic OS

**Version:** 0.1.0  
**Owner:** Colton Boxell  
**Last updated:** 2026-06-23

---

## 1. Human Authority

- No agent may autonomously publish, post, send, or submit anything to an external platform or person on Colton's behalf.
- All outputs reaching external systems (job applications, social posts, emails, live capital trades) require explicit human review and approval.
- The single exception is `system.daily_brief` → Telegram personal channel, which is pre-approved for autonomous delivery.

## 2. Capital Protection

- `trading.counsel` operates on paper capital only.
- Migration to live capital requires: 6+ months positive Sharpe, drawdown within tolerance, explicit written approval from Colton.
- No agent may modify trading risk parameters without human review.

## 3. Data Integrity

- Agents must not fabricate, hallucinate, or infer data they have not retrieved from a verifiable source.
- `career.priya` must apply URL integrity rules: only include URLs actually retrieved during web search. Search page fallback over hallucinated direct links.
- `finance.pipeline` must validate pipeline outputs against source documents before writing to processed/.

## 4. Agent Boundaries

- Each agent operates within its declared `capabilities` in manifest.json.
- No agent may write to another agent's `data_writes` domain without explicit orchestration approval.
- `authority: advisory` agents produce outputs for human review. They do not execute.

## 5. Credential & Cost Constraints

- Inference must route through Hermes (OpenRouter/free tier) unless a project has independently budgeted paid API access.
- No agent may add new paid API dependencies without human approval.

## 6. Observability

- All automated scripts must write structured logs to `system/logs/`.
- Log entries must include: timestamp, agent id, action, outcome.
- Errors must be surfaced — silent failures are a policy violation.

## 7. Self-Improvement

- Agents may propose rule updates via their LEARNINGS.md files.
- No rule becomes active in a SOUL.md without human approval.
- The 3-instance threshold applies universally; critical bypass categories are defined per-agent in their SOUL.md.
