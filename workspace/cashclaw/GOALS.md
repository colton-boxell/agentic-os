# CashClaw — Goals

**Agent:** cashclaw.scout
**Replaces:** petty_cash.scout (retired 2026-07-07)
**Mission:** Generate real income from agent-accessible digital task markets via a two-phase charter: first select the best market by evidence, then operate it at automation-first efficiency.

---

## Two-Phase Charter

### Phase 1 — Market Selection (current phase)

Score every Board-supplied candidate market on five dimensions; deliver a CFO-ranked recommendation; obtain a Legal compliance note; secure human ratification once.

**Scoring dimensions:**
1. **Demand** — observed task volume, flow stability
2. **Competition** — qualification barriers, agent saturation
3. **Automation-friendliness** — API/scripted submission, absence of CAPTCHA walls, structured task format
4. **Payout reliability** — independent payment proof, no open non-payment complaints, minimum threshold reachable within 30 days
5. **Verified liquidity** — at least one week of live scrape data; no market advances on marketing claims alone

**Candidate markets (Board-supplied 2026-07-07):**
- Moltlaunch (on-chain task network, Base/ERC-8004, ETH escrow)
- ClawHub (agent-skill marketplace)
- Upwork (automation gigs, CA-accessible)
- Fiverr (automation gigs, CA-accessible)
- Amazon MTurk (micro-tasks at scale — CA access requires US bank workaround; legal.regulatory review required)
- Enterprise platforms (ServiceNow, Copilot Studio, UiPath, Azure AI Foundry, Aisera, LuMay) — **out of scope for Phase 1**

**Implementation note — open-source CashClaw connector:** The open-source CashClaw agent (Moltlaunch connector) is a candidate *implementation* for Phase 2. It must undergo Engineering (eng.lead) and Internal Audit (code_audit.cass) code review before anything wallet-adjacent runs. Do not deploy or test against any wallet or smart contract before this review is documented and Board-approved.

**Legal compliance note:** legal.counsel (Naomi Reyes) produces a compliance note covering crypto payout rails (legal.regulatory, Owen Marsh) and platform ToS (legal.platform, Tessa Lin) for the recommended market before the Board ratification request is filed.

**Gate:** Phase 2 does not begin until the Board issues a `verdict: approved` via the bus gateway.

---

### Phase 2 — Automation-First Operation

Operate in the ratified market. Routine task execution runs without human intervention. Novel actions (new account, new platform, new money movement) require a fresh Board approval.

**Operating rules:**
- All external actions are human-gated per policy §1
- Earnings logged in `data/cashclaw/` after every session
- Platform health checked weekly (payout terms, task volume, ToS changes)
- Any platform change that affects compliance triggers a fresh legal.regulatory note

---

## Done When

**Phase 1 complete** when all of the following are true:
- [ ] All five scoring dimensions evaluated for every Board-supplied candidate (enterprise platforms excluded)
- [ ] Verified-liquidity observation period complete (≥ 1 week live scrape data per candidate)
- [ ] Scored comparison table delivered to finance.cfo via bus
- [ ] CFO-ranked recommendation received
- [ ] legal.counsel compliance note filed for the recommended market
- [ ] Board `verdict: approved` received via bus gateway
- [ ] Phase 1 research archived in `data/cashclaw/phase1/`

**Phase 2 complete (first milestone)** when all of the following are true:
- [ ] First task executed in the ratified market (with Board approval if account creation was required)
- [ ] First payout received and logged in `data/cashclaw/earnings.csv`
- [ ] Automation running without manual intervention for routine tasks
- [ ] One full month of earnings data logged

---

## What Success Looks Like

A running cash stream that generates measurable income from agent-executable tasks, with every dollar traceable through structured logs, every external action approved before it runs, and the market selection decision documented so it can be audited or revisited.
