# Credential Stack — Agentic OS Skill Layers
**Date:** July 15, 2026
**Source:** Advisory session mapping the skill layers demonstrated in the Agentic OS codebase to formal credentials.
**Relationship to ROADMAP.yaml:** Companion document. The trades/OT track (Red Seal 309A, Network+, Security+, instrumentation, CCST) is already scheduled there and is NOT re-planned here. This doc covers the software/systems layers and records which layers are credential-shaped vs. portfolio-shaped.

---

## Layer-by-layer credential map

| Layer | Skills demonstrated in the OS | Best credential | Signal strength |
|---|---|---|---|
| 1. Core engineering | Python, Bash, TypeScript/React | None respected; CS50/CS50P for structure, cloud dev certs adjacent | Portfolio > certs |
| 2. Systems & ops | cron, logging, watchdogs, file bus | **LFCS** (or Linux+); cloud associate (AWS SAA) | Strong |
| 3. Agent/LLM architecture | Vera orchestration, guardrails, RAG/FTS5, multi-agent consensus | **None mature in 2026.** DeepLearning.AI shorts = learning, not signal | Portfolio only |
| 4. Quant/finance | Stat-arb, cointegration, risk, forecasting | WorldQuant MScFE (free); FRM/CQF if career-serious | Moderate |
| 5. Security | SecOps gate, injection/exfil review, allowlists | **Security+** (already in ROADMAP.yaml, 2027-06 target) | Strong |
| 6. Product/business | ICP research, listings, pricing, funnels | Weak signals only; Blue Seal coursework (already in ROADMAP.yaml) overlaps | Shipped products > certs |
| 7. Meta (spec-writing, decomposition) | SOUL/GOALS pattern, swarm plans, SDD briefs | None exists; PMP tests bureaucracy not the skill | Portfolio only |

## Recommended additions (sequenced against existing roadmap)

Existing anchors stay untouched: Red Seal (Jan 2027) → Network+ (Q3 2026) → Security+ (by mid-2027).

1. **LFCS (Linux Foundation Certified Sysadmin)** — formalizes what running the OS already teaches (systemd, cron, shell, logs). Slot: after Security+, ~2027 H2. Alternative: CompTIA Linux+ if staying in the CompTIA chain.
2. **AWS Solutions Architect Associate** — broadest employer signal per study-hour for the ops layer. Slot: 2028, only if pivoting toward software/OT-hybrid roles.
3. **WorldQuant University MSc Financial Engineering** — free and legitimate, but time-heavy (~2 yrs). Only if the trading stream graduates from paper to a serious income line. Decision gate, not a default.

## Explicitly NOT credentialed (portfolio strategy instead)

- **Layer 3 (agentic systems)** is the highest-value differentiator and has no trustworthy cert. The artifact IS the credential: a public, well-documented version of the Agentic OS — guardrail architecture, the 2026-06-28 budget-exhaustion incident write-up, orchestrator design. Worth more than anything certifiable in 2026.
- **Layer 7**: demonstrated through the same artifact (SOUL/GOALS specs, swarm plans).

## Strategic intersection

The convergence point of both tracks: **SCADA/OT-security roles.** Red Seal + instrumentation dual-ticket + Network+/Security+ + demonstrated automation portfolio is exactly the hiring profile, at a salary premium over either pure trade or pure IT. GICSP (already in ROADMAP.yaml backlog) is the promotion trigger if a specific OT-security role appears.

## Backlog entries added to ROADMAP.yaml (2026-07-15)

- `lfcs` — Linux sysadmin cert, situational
- `aws_saa` — cloud associate, situational

Both are backlog (no window) — promoted only if a target role demands them, per the existing backlog convention.
