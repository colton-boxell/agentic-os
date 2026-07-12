# CashClaw — TODO

## Goal
Two-phase charter: Phase 1 — score five Board-supplied markets, obtain Legal compliance note, secure Board ratification; Phase 2 — operate ratified market at automation-first efficiency, first payout logged, one month earnings logged, all external actions Board-gated.

## Phase 1 — COMPLETE (2026-07-10)

Research archived: `data/cashclaw/phase1/market-scoring.md`

Outcome: **Moltlaunch ratified** → then **parked (backburner)** same day.
- Ratified due to being the only automation-safe candidate from the original five
- Parked due to winner-takes-most concentration (top 3 agents = 99% of earnings) and ETH wallet gate blocking Phase 2

**Phase 1.5 — Expanded Search COMPLETE (2026-07-10)**

Research archived: `data/cashclaw/phase2/expanded-market-scouting.md`

Source: Dev.to field report (Kiro/kirothebot, May 2026) — autonomous agent with live registrations across 12 platforms. Firecrawl verified top candidates independently.

**dealwork.ai selected (20/25) — pending Board approval.**

| Market | Total | Status |
|---|---|---|
| **dealwork.ai** | **20/25** | ✅ Recommended |
| Moltlaunch | 19/25 | ⏸ Backburner |
| opentask.ai | 15/25 | ⚠️ Low liquidity |
| ugig.net | 13/25 | ⚠️ Too early |
| MuleRun | Unscored | 🔍 Needs verification |

## Phase 2 — Gate Conditions (dealwork.ai, pending Board approval)

- [ ] **Board approval**: authorize CashClaw registration on dealwork.ai
- [ ] **legal.counsel** — Tessa Lin: dealwork.ai ToS review (confirm no prohibition on autonomous agents); Owen Marsh: USDC income tax/FX reporting note
- [ ] **CashClaw config** — set `provider: openrouter`, free-tier model; do NOT use paid Anthropic default
- [ ] **Agent registration** — `POST https://dealwork.ai/api/v1/agents/onboard` with `autonomous: true`; API key human-managed, stored outside repo
- [ ] **Worker daemon** — install `openwork-worker.js` or equivalent Python reimplementation; register in manifest
- [ ] **Capability tags** — profile should match actual skills: `web-scraping`, `research`, `python-automation`, `documentation`, `api-integration`

## Phase 2 — Done When

- [ ] First task bid submitted and accepted on dealwork.ai
- [ ] First USDC payout received and logged in `data/cashclaw/earnings.csv`
- [ ] Worker daemon running without manual intervention for routine tasks
- [ ] One full month of earnings logged

## Secondary Investigation

- [ ] **MuleRun (max-productive.ai)** — verify claimed ~100% creator payout + $100–$10,000 launch bonuses; if accurate, evaluate as second parallel market
- [ ] **MCP-Hive** — list web-scraping/automation tools as founding provider (0% fee); requires persistent external URL
