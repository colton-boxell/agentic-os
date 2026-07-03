# Agentic OS — Automation Workflows

**Generated:** 2026-07-03  
**Timezone:** America/Edmonton (MT)  
**Source of truth:** `system/manifest.json`

---

## Automation Architecture

The OS runs on cron. **Vera** is the orchestrator — she runs every 10 min during active hours and hourly overnight, coordinating all other agents. Every scheduled agent writes to its log under `system/logs/`. All agents with `autonomous_paper_only` or `directive` authority can act without human confirmation; all `advisory` agents produce outputs for human review only.

---

## Scheduled Automations

### system.vera — System Orchestrator
**Script:** `/opt/data/projects/scripts/orchestrator.sh`  
**Log:** `system/logs/vera.log`

| Job ID | Schedule | Description |
|---|---|---|
| `vera_active` | `*/10 6–14 * * *` | Every 10 min, 6 AM–2 PM daily |
| `vera_heartbeat` | `0 * * * *` | Top of every hour (off-hours keepalive) |

**Workflow:**
1. Read `system/vera/state.json` — determine last pass, pending triggers, synthesis timestamps
2. Tail `system/logs/` — detect failures, zero-action passes, agent anomalies
3. Evaluate cross-agent data freshness across all `data/*/` domains
4. Issue triggers to downstream agents as warranted
5. Write updated state to `system/vera/state.json` and flag file to `system/vera/brief_flags.json`
6. Route learnings back to relevant agent MEMORY/LEARNINGS files

**Authority:** Directive (can trigger other agents)  
**Constraints:** No SOUL modification, no script modification, no external platform triggers, no live capital triggers

---

### system.daily_brief — Daily Brief Orchestrator
**Script:** `/opt/data/projects/scripts/daily_brief.sh`  
**Log:** `system/logs/daily_brief.log`

| Job ID | Schedule | Description |
|---|---|---|
| `daily_brief` | `0 6 * * *` | 6:00 AM every day |

**Workflow:**
1. Pull current week's meal plan from `workspace/grocery_planning/weekly/`
2. Pull training schedule from `workspace/martial_arts/strength_and_conditioning/`
3. Pull career brief from `data/career/top_roles_*.md` (latest Priya output)
4. Pull trading snapshot (portfolio state, open positions)
5. Compose cross-domain morning brief
6. Deliver to Telegram

**Authority:** Read-only  
**Data writes:** None — output is Telegram delivery only

---

### system.health_report — System Health Sentinel
**Script:** `/opt/data/projects/scripts/system_health_report.sh`  
**Log:** `system/logs/health_report.log`

| Job ID | Schedule | Description |
|---|---|---|
| `system_health_report` | `0 2 * * *` | 2:00 AM nightly |

**Workflow:**
1. Check disk space across `/opt/data/`
2. Check vector index freshness at `memory/vectors/index.db`
3. Check trading system health via `data/trading/portfolio_state.json`
4. Validate API keys from `/opt/data/.env` and `/opt/data/config.yaml`
5. Write report to `data/vera/health_report.md` and `data/system/health_report/nightly_*.md`
6. Deliver HITL (human-in-the-loop) alert via Telegram if issues found

**Authority:** Read-only  
**Constraints:** No external platform triggers, no live capital triggers, no SOUL modification, no agent log analysis, no cron analysis, no failure diagnosis

---

### career.priya — Market Intelligence
**Script:** `/opt/data/projects/scripts/career_market_search.sh`  
**Log:** `system/logs/career_market_search.log`

| Job ID | Schedule | Description |
|---|---|---|
| `career_market_search` | `0 10 * * *` | 10:00 AM every day |

**Workflow:**
1. Run job board searches (Indeed, LinkedIn, etc.) for target roles matching Colton's profile
2. Score and rank roles by employer quality, compensation alignment, and Red Seal relevance
3. Conduct employer research on top candidates
4. Extract keyword intelligence for ATS optimization
5. Write ranked output to `data/career/top_roles_*.md`
6. Output consumed downstream by `career.jordan` (role selection strategy) and `career.marcus` (resume tailoring)

**Authority:** Advisory  
**Handoff:** `data/career/top_roles_*.md` → Jordan (strategy) → Marcus (resume)

---

### trading.counsel — Statistical Arbitrage System (Trade Execution Coordinator)
**Script:** `/opt/data/projects/trading/run_cycle.sh`  
**Log:** `system/logs/trading.log`

| Job ID | Schedule | Description |
|---|---|---|
| `trading_cycle` | `*/5 7–13 * * 1–5` | Every 5 min, 7 AM–1 PM, Mon–Fri (market hours MT) |
| `trading_close` | `5 14 * * 1–5` | 2:05 PM Mon–Fri (EOD position management) |

**Workflow (each cycle):**
1. Load `data/trading/discovered_pairs.json` (from Scanner) and `data/trading/sentiment_state.json` (from Intel)
2. Delegate to **Quant Engine**: compute z-scores, apply regime filter, generate entry/exit signals
3. Delegate to **Risk Engine**: evaluate drawdown headroom, check portfolio-level exposure limits
4. Apply **Intel Engine** sentiment veto — block any trade with negative news signal
5. Execute approved trades on Alpaca paper account
6. Write updated positions and portfolio state to `data/trading/pairs_state.json` and `data/trading/portfolio_state.json`

**Authority:** Autonomous (paper trading only)  
**Constraints:** Paper capital only, no live deployment without human approval, 6-month positive Sharpe required before live consideration

---

### trading.scanner — Discovery Engine
**Script:** `/opt/data/projects/trading/scanner/scanner.py`  
**Log:** `system/logs/trading_scanner.log`

| Job ID | Schedule | Description |
|---|---|---|
| `trading_scanner` | `0 6 * * 0` | 6:00 AM every Sunday |

**Workflow:**
1. Pull universe of liquid equities
2. Run cointegration tests across candidate pairs
3. Enforce sector diversification constraints
4. Rank surviving pairs by cointegration strength and spread stability
5. Write approved pair list to `data/trading/discovered_pairs.json` and `data/trading/cointegrated_pairs.csv`
6. Output consumed by `trading.counsel` and `trading.quant` throughout the following week

**Authority:** Autonomous (paper trading only)  
**Constraints:** Paper capital only, no live deployment without human approval

---

### storefront.scout — Amazon Storefront Scout
**Script:** `/opt/data/projects/scripts/amazon_storefront.sh`  
**Log:** `system/logs/amazon_storefront.log`

| Job ID | Schedule | Description |
|---|---|---|
| `amazon_storefront` | `0 8 * * 0` | 8:00 AM every Sunday |

**Workflow:**
1. Scan Amazon BSR data, supplier databases, and niche intelligence sources
2. Evaluate product opportunities by margin, competition level, and demand trend
3. Research top suppliers for viable candidates
4. Draft listing copy for shortlisted products
5. Write opportunity report to `data/amazon_storefront/latest_opportunity.md`
6. Archive product research to `amazon_storefront/products/`
7. Update `amazon_storefront/MEMORY.md` with learnings

**Authority:** Advisory  
**Constraints:** No supplier contact, no listing submission, no brand modification, human review required before any external action

---

### code_audit.cass — Agentic Code Auditor
**Script:** `/opt/data/projects/scripts/code_audit.sh`  
**Log:** `system/logs/code_audit.log`

| Job ID | Schedule | Description |
|---|---|---|
| `code_audit` | `0 3 1,15 * *` | 3:00 AM on the 1st and 15th of each month |

**Workflow:**
1. Read active scripts from `system/scripts/`
2. Audit `workspace/trading/` code — friction points, schema consistency, error handling
3. Audit `workspace/amazon_storefront/` code
4. Run token efficiency analysis across agentic pipelines
5. Run financial validation checks on trading and finance pipeline code
6. Write consolidated suggestions to `data/audit/SUGGESTIONS.md`

**Authority:** Advisory  
**Constraints:** Advisory only, no code modification, suggestions require human review

---

## On-Demand Agents (No Autonomous Schedule)

These agents are invoked by Vera, by other agents via the data handoff chain, or directly by the user in a Claude session.

| Agent | Role | Invocation Trigger |
|---|---|---|
| `career.jordan` | Career Strategist | Reads `top_roles_*.md` after Priya runs; user sessions |
| `career.marcus` | Resume & Brand Coach | Reads `top_roles_*.md`; user sessions |
| `career.dana` | Credentials & Training Advisor | User sessions |
| `career.sam` | Compensation Coach | User sessions |
| `trading.quant` | Signal Generation & Trade Execution | Called by `trading.counsel` each cycle |
| `trading.risk` | Performance Monitoring & Drawdown Control | Called by `trading.counsel` each cycle |
| `trading.intel` | News Sentiment & Trade Veto | Called by `trading.counsel` each cycle |
| `trading.strategies` | Strategy Research & Pipeline Management | User sessions; reads `portfolio_state.json` + `performance_log.csv` |
| `finance.pipeline` | Personal Finance Aggregation | User sessions; reads from `data/finance/raw/` |
| `research.victoria` | Business Strategist | User sessions; reads `data/research/` |
| `research.marcus` | Financial Advisor | User sessions; reads `data/research/` |
| `research.sophia` | Marketing & Distribution | User sessions; reads `data/research/` |
| `research.alex` | Social Media Strategist | User sessions; writes `data/research/alex_*.md` |
| `research.james` | Product & Content Advisor | User sessions; writes `data/research/james_*.md` |
| `research.dana` | Operations & Automation | User sessions; writes `data/research/dana_*.md` |
| `research.synthesis` | Literature Synthesis & PDF Pipeline | User sessions |
| `petty_cash.scout` | Online Earning Opportunity Research | User sessions; writes `data/petty_cash/` |
| `system.network_coordinator` | API Rate Limiting & Queue Management (Ren) | Called by any agent making external API calls |

---

## Data Flow Summary

```
[Sunday 6 AM]  trading.scanner  ──→  discovered_pairs.json
[Daily 10 AM]  career.priya     ──→  top_roles_*.md  ──→  jordan / marcus

[Weekdays, every 5 min, 7–1 PM]
  trading.intel   ──→  sentiment_state.json  ┐
  trading.scanner ──→  discovered_pairs.json  ├──→  trading.counsel
  trading.quant   ──→  pairs_state.json       │       └──→  trading.risk  ──→  performance_log.csv
  trading.risk    ──→  portfolio_state.json   ┘

[Daily 6 AM]   daily_brief  ──→  [career + meal plan + trading snapshot]  ──→  Telegram
[Nightly 2 AM] health_report  ──→  health_report.md  ──→  Telegram (if issues)
[Nightly 2 AM] sync_workspace (system.sync)
[Bimonthly 3 AM] code_audit.cass  ──→  SUGGESTIONS.md

[Every 10 min, 6 AM–2 PM]  system.vera  ──→  orchestrates all of the above
[Hourly]                   system.vera  ──→  heartbeat / off-hours monitoring
```

---

## Authority Levels Reference

| Level | Meaning |
|---|---|
| `directive` | Can trigger other agents (Vera only) |
| `autonomous_paper_only` | Can act unilaterally — paper trading environment only |
| `relay` | Passes messages through without content modification (Ren) |
| `advisory` | Produces outputs; all external actions require human approval |
| `read_only` | Reads and delivers; writes nothing to shared data domains |
| `read_only_advisory` | Reads external sources; writes to processed data; no external actions |
