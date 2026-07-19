# Repository Integration Evaluation — 7 candidate repos

**Date:** 2026-07-18
**Scope:** Fit assessment for the prospecting, trading, and orchestration layers. Judge0 is handled separately (`docs/superpowers/specs/2026-07-18-judge0-coding-drills-design.md`) as a dashboard build.
**Verdict scale:** ADOPT (use largely as-is) · ADAPT (cherry-pick pieces) · HOLD (useful but off critical path) · REJECT (bad fit / license / redundant).

Guiding constraints from the OS: free-tier / `:free` models only, network only through Ren (`network_coordinator`), inference only through Hermes, agents are advisory (human approval before external action), trading is paper-only, no license that conflicts with a profit-oriented system.

---

## Summary table

| Repo | Layer | Verdict | License | One-line reason |
|---|---|---|---|---|
| claude-ads | Prospecting | **ADAPT** | MIT | Read-only-with-approval-gates matches the advisory-agent model; take the audit/report skill. |
| camofox-browser | Prospecting / network | **ADAPT** | MIT | Stealth REST browser; adopt as a Ren-gated scrape backend. |
| Vibe-Trading | Trading | **ADAPT (selective)** | MIT | Take backtest engine + data-loader registry; skip live/autonomous trading. |
| andrej-karpathy-skills | Orchestration | **REJECT (redundant)** | MIT | Its 4 principles are already verbatim in `CLAUDE.md`. |
| FinceptTerminal | Trading | **REJECT** | AGPL-3.0 + commercial license | Commercial-use license + $50k/yr liquidated damages — incompatible. |
| hyperframes | Prospecting / social | **HOLD** | Apache-2.0 | Great HTML→MP4 for social video, but heavy and off critical path. |
| open-generative-ai | Prospecting / social | **HOLD → lean REJECT** | MIT | Muapi.ai gateway / heavy local GPU inference collides with free-tier + Hermes. |

---

## ADAPT — queued as future project cycles

### 1. claude-ads → prospecting (`amazon_storefront`, `sales`)
- **What it is:** Python toolkit automating paid-media ops across 12 ad platforms; read-only by default, mutations behind multi-stage approval gates (capability check, idempotency, rollback). MIT, 7.2k★, actively maintained (v2.0.1).
- **Why it fits:** Its safety posture is architecturally identical to this OS's advisory model — bounded workers, schema-validated findings, deterministic pass/fail scoring, human approval before any external change. That's the same shape as our agents.
- **Adopt:** the **audit → plan → report** skill pattern and the schema-validated findings format, retargeted at storefront/listing competitive intel.
- **Do NOT adopt:** all 12 platform connectors, or any live-mutation path (would violate the human-approval invariant unless routed through the existing approval flow).
- **Integration point:** a new advisory skill/agent feeding `data/amazon_storefront/` opportunities; network via Ren; inference via Hermes.
- **Effort:** medium. Next step: its own brainstorm → spec.

### 2. camofox-browser → prospecting / network layer (behind Ren)
- **What it is:** REST headless browser on Camoufox (anti-detect Firefox fork). MIT, 7.8k★, v1.11.2. Accessibility snapshots ~90% smaller than raw HTML, stable element refs, session isolation, proxy/GeoIP.
- **Why it fits:** Directly solves scrape targets that block plain fetches (Cloudflare/bot detection) which the current network path can't reach. REST design slots cleanly **behind Ren** as a gated backend — not a direct agent tool.
- **Adopt:** run as a loopback service; expose only through `network_coordinator` so rate-limiting and the network-gating invariant hold.
- **Watch:** ~300MB browser binary; anti-detect use must stay within the OS's own authorized-use posture (scraping public data for our own prospecting, not evasion for its own sake).
- **Integration point:** Ren gains a "stealth fetch" backend; no agent talks to it directly.
- **Effort:** medium. Next step: its own brainstorm → spec (pair naturally with claude-ads, which optionally uses Playwright capture).

### 3. Vibe-Trading → trading (selective extraction)
- **What it is:** MIT, actively maintained (778 commits). Layered plan → ground → execute → validate → deliver. 19 data loaders with fallback chains, market-specific backtest engines, Monte Carlo / walk-forward validation, multi-agent research presets, MCP export.
- **Why it fits:** The **backtest + validation engine** and the **composable data-loader registry with fallback chains** are exactly the reusable, model-agnostic pieces our trading workspace needs — and they run without paid data or live brokers.
- **Adopt:** data-loader registry pattern (fallback chains) and the backtest/validation engine as reference for `workspace/trading/quant/`.
- **Do NOT adopt:** live broker integrations or autonomous execution — violates the **paper-only** invariant. Keep any autonomy bounded to paper capital + human approval.
- **Watch:** LLM providers are per-token; must route through Hermes `:free`, not the repo's default paid providers.
- **Effort:** medium-high (selective port, not a drop-in). Next step: its own brainstorm → spec.

---

## REJECT

### andrej-karpathy-skills — redundant
MIT, but it's four markdown principles (Think Before Coding, Simplicity First, Surgical Changes, Goal-Driven Execution) that are **already verbatim** the behavioral guidelines in `~/.claude/CLAUDE.md`. Nothing to integrate — the OS already operates this way. No action.

### FinceptTerminal — license-incompatible
C++/Qt Bloomberg-style terminal, 28.6k★. **Dual-licensed AGPL-3.0 + a proprietary Commercial License required for *any* business use, including forks, with liquidated damages from USD 50k/yr.** A profit-oriented OS cannot use it. Also: moving to monthly/low maintenance, heavy Qt6 dependency. If a specific quant capability is wanted, use its underlying **QuantLib** (separately MIT) directly instead of anything from this repo.

---

## HOLD

### hyperframes — parked
Apache-2.0, 36k★, HTML/CSS/animation → deterministic MP4. Genuinely strong for `social_post_pipeline` video generation and has agent skills built in. **Parked** because it's heavy (Puppeteer + FFmpeg, Node 22) and social video is off the current critical path. Revisit when a concrete recurring video need appears.

### open-generative-ai — hold, leaning reject
MIT, 24k★, self-hosted media studio (200+ models). Attractive on paper, but leans on the **Muapi.ai cloud gateway** or heavy **local GPU inference** — both collide with the free-tier constraint and the Hermes-only inference invariant. Only revisit if a concrete media-generation need materializes *and* a truly free/local path is confirmed.

---

## Queued next cycles (the 3 ADAPTs)

Each becomes its own brainstorm → spec → build, **not started now**:

1. **claude-ads → storefront/sales advisory audit skill** (prospecting)
2. **camofox-browser → Ren stealth-fetch backend** (network) — pairs with #1
3. **Vibe-Trading → backtest engine + data-loader registry** (trading, paper-only)
