# Stream Spec Stub: CashClaw Market Selection

**Goal:** Score and rank the Board-supplied candidate markets (Moltlaunch, ClawHub, Upwork, Fiverr, MTurk) on five dimensions (demand, competition, automation-friendliness, payout reliability, verified liquidity) and deliver a CFO-ranked recommendation with a Legal compliance note for Board ratification.

**Owner Division:** CashClaw (`cashclaw`), with CFO and Legal in review roles.

**Human Gates:**
- Board must ratify market selection once before Phase 2 operation begins (single human gate, then automation runs)
- All external actions in Phase 2 are human-gated per policy §1
- Wallet-adjacent code (Moltlaunch open-source connector) requires Engineering (eng.lead) AND Internal Audit (code_audit.cass) code review before any deployment
- Crypto payout rails require legal.regulatory compliance note before Phase 2 operation on those platforms

**Done When:** Board issues `verdict: approved` for a specific market and Phase 2 automation is running with first payout logged.

**Full Spec:** via its own brainstorm → spec → plan cycle. This stub does not constitute a design.
