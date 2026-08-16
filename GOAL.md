# GOAL.md — Agentic OS North Star

*Read by Iris (portfolio planning) and Vera (synthesis context). This is the
single source of truth for what the OS is for — no project or agent output
should contradict it.*

---

## The goal

**$3.1M cumulative revenue** across three business streams. Tracked in
`data/finance/revenue_ledger.csv` (stream taxonomy in
`workspace/platform_accounting/scripts/ledger.py`), reported via
`workspace/platform_accounting` (weekly cron `finance.pipeline`, Sun 18:30).

## The three streams

| Stream | Canonical id | Workspace | Stage |
|---|---|---|---|
| Website building | `website_leads` | `workspace/website-leads` | Validating — animated demo sites for no-website local businesses |
| Gym management automation | `gym_management` | `workspace/gym_management` | Pre-product — wedge-then-suite automation built against a design-partner gym |
| Digital research products | `products` | `workspace/research_synthesis` | Earning — Chinook Brief, Starter Kit |

No stream is grown or funded outside this table. A stream stalling silently
between "built" and "running end-to-end on its own" is the one failure mode
the OS exists to prevent.

## The ship

Every project is held to six architecture tenets, defined and mechanically
checked in `ARCHITECTURE.md` / `system/scripts/architecture_audit.py`:

1. **Idempotent** — every scheduled write path states what makes rerunning it safe.
2. **Self-healing** — every scheduled process states what happens if it crashes mid-run.
3. **Autonomous** — an agent's stated authority always matches a real, declared capability.
4. **Scalable** — every scheduled loop states its own ceiling.
5. **Self-improving** — every agent has a real `LEARNINGS.md`.
6. **Extensible** — new capability is added by registering a project, not editing shared code.

A tenet gap doesn't block registration — it's logged
(`system/logs/architecture_gaps.jsonl`) and either closed by the
`system.medic` repair loop or surfaced to the human digest.

## How the OS serves the goal

Vera (`system.vera`) orchestrates on schedule; Iris (`system.iris`) plans —
regenerating `docs/TODO.md` from this file plus filesystem state. Registered
agents are `advisory` by default: they produce output for human review, not
external action, unless the manifest states otherwise. Inference runs
free-tier only, through Hermes via the loopback OmniRoute proxy.

## Standing constraints

- No agent output reaches an external platform or person without human
  approval (sole exception: `system.daily_brief` → Telegram).
- Never fabricate or infer data — read it from source files.
- Free-tier (`:free`) models only. No new paid API dependency without
  explicit human approval.
- Trading, if ever re-activated, operates on paper capital only; live capital
  requires explicit written approval (`system/policies/global.md` §2).
