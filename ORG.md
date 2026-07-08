<!--
  GENERATED FILE — DO NOT HAND-EDIT.
  Source of truth: system/manifest.json (org fields written by sync_workspace.py).
  Regenerate with: python3 system/scripts/gen_org.py
  Drift check:     python3 system/scripts/gen_org.py --check
-->

# ORG.md — Agentic OS Organization Chart

Generated from `system/manifest.json`. The org chart is data: each agent's
`category`, `division`, `reports_to`, `persona`, and `invoke` fields live in
the manifest and are rendered here. Do not hand-edit this file — run
`python3 system/scripts/gen_org.py` instead.

## 1. Org Chart

### business

- **audit**
  - `code_audit.cass` — Cass → reports to `board`

- **cashclaw**
  - `cashclaw.scout` — CashClaw Scout → reports to `board`

- **engineering**
  - `eng.automation` — Ruby Tran → reports to `eng.lead`
  - `eng.lead` — Elias Kovac → reports to `board`
  - `eng.platform` — Felix Okafor → reports to `eng.lead`
  - `system.network_coordinator` — Ren → reports to `eng.lead`

- **executive**
  - `finance.cfo` — CFO → reports to `board`
  - `growth.cmo` — CMO → reports to `board`
  - `system.iris` — Iris → reports to `board`
  - `system.vera` — Vera → reports to `board`

- **finance**
  - `finance.pipeline` — Finance Pipeline → reports to `board`

- **hr**
  - `hr.curator` — HR Curator → reports to `board`
  - `hr.registrar` — HR Registrar → reports to `board`

- **legal**
  - `legal.counsel` — Naomi Reyes → reports to `board`
  - `legal.platform` — Tessa Lin → reports to `legal.counsel`
  - `legal.regulatory` — Owen Marsh → reports to `legal.counsel`

- **products-rnd**
  - `research.alex` — Alex Reyes → reports to `board`
  - `research.dana` — Dana Kowalski → reports to `board`
  - `research.james` — James Okafor → reports to `board`
  - `research.marcus` — Marcus Reid → reports to `board`
  - `research.sophia` — Sophia Alvarez → reports to `board`
  - `research.synthesis` — Research Synthesis → reports to `board`
  - `research.victoria` — Victoria Chen → reports to `board`

- **quant**
  - `trading.counsel` — Trading Counsel → reports to `board` _(deprecated)_
  - `trading.intel` — Intelligence Engine → reports to `board` _(deprecated)_
  - `trading.quant` — Quant Engine → reports to `board` _(deprecated)_
  - `trading.risk` — Risk Engine → reports to `board` _(deprecated)_
  - `trading.scanner` — Discovery Engine → reports to `board` _(deprecated)_
  - `trading.strategies` — Strategies Engine → reports to `board` _(deprecated)_
  - `whale_desk.advocate` — Devil's Advocate → reports to `board`
  - `whale_desk.base_rate` — Base-Rate Skeptic → reports to `board`
  - `whale_desk.liquidity` — Liquidity Critic → reports to `board`
  - `whale_desk.resolution` — Resolution-Risk Lawyer → reports to `board`
  - `whale_desk.thesis` — Thesis Defender → reports to `board`

- **storefront**
  - `storefront.scout` — Amazon Storefront Scout → reports to `board`

### home

- **(unassigned)**
  - `petty_cash.scout` — Petty Cash Scout → reports to `board` _(retired)_
  - `system.daily_brief` — Daily Brief Orchestrator → reports to `board`
  - `system.health_report` — System Health Sentinel → reports to `board`
  - `system.sync` — Workspace Sync → reports to `board`
  - `system.vectors` — Vector Ingest → reports to `board`

- **home**
  - `career.dana` — Dana Hill → reports to `board`
  - `career.jordan` — Jordan Walsh → reports to `board`
  - `career.marcus` — Marcus Lee → reports to `board`
  - `career.priya` — Priya Sharma → reports to `board`
  - `career.sam` — Sam Reyes → reports to `board`

## 2. Persona Roster

| Persona | Agent ID | Category | Division | Reports To |
|---|---|---|---|---|
| Dana Hill | `career.dana` | home | home | `board` |
| Jordan Walsh | `career.jordan` | home | home | `board` |
| Marcus Lee | `career.marcus` | home | home | `board` |
| Priya Sharma | `career.priya` | home | home | `board` |
| Sam Reyes | `career.sam` | home | home | `board` |
| CashClaw Scout | `cashclaw.scout` | business | cashclaw | `board` |
| Cass | `code_audit.cass` | business | audit | `board` |
| Ruby Tran | `eng.automation` | business | engineering | `eng.lead` |
| Elias Kovac | `eng.lead` | business | engineering | `board` |
| Felix Okafor | `eng.platform` | business | engineering | `eng.lead` |
| CFO | `finance.cfo` | business | executive | `board` |
| Finance Pipeline | `finance.pipeline` | business | finance | `board` |
| CMO | `growth.cmo` | business | executive | `board` |
| HR Curator | `hr.curator` | business | hr | `board` |
| HR Registrar | `hr.registrar` | business | hr | `board` |
| Naomi Reyes | `legal.counsel` | business | legal | `board` |
| Tessa Lin | `legal.platform` | business | legal | `legal.counsel` |
| Owen Marsh | `legal.regulatory` | business | legal | `legal.counsel` |
| Petty Cash Scout | `petty_cash.scout` | home | (unassigned) | `board` |
| Alex Reyes | `research.alex` | business | products-rnd | `board` |
| Dana Kowalski | `research.dana` | business | products-rnd | `board` |
| James Okafor | `research.james` | business | products-rnd | `board` |
| Marcus Reid | `research.marcus` | business | products-rnd | `board` |
| Sophia Alvarez | `research.sophia` | business | products-rnd | `board` |
| Research Synthesis | `research.synthesis` | business | products-rnd | `board` |
| Victoria Chen | `research.victoria` | business | products-rnd | `board` |
| Amazon Storefront Scout | `storefront.scout` | business | storefront | `board` |
| Daily Brief Orchestrator | `system.daily_brief` | home | (unassigned) | `board` |
| System Health Sentinel | `system.health_report` | home | (unassigned) | `board` |
| Iris | `system.iris` | business | executive | `board` |
| Ren | `system.network_coordinator` | business | engineering | `eng.lead` |
| Workspace Sync | `system.sync` | home | (unassigned) | `board` |
| Vector Ingest | `system.vectors` | home | (unassigned) | `board` |
| Vera | `system.vera` | business | executive | `board` |
| Trading Counsel | `trading.counsel` | business | quant | `board` |
| Intelligence Engine | `trading.intel` | business | quant | `board` |
| Quant Engine | `trading.quant` | business | quant | `board` |
| Risk Engine | `trading.risk` | business | quant | `board` |
| Discovery Engine | `trading.scanner` | business | quant | `board` |
| Strategies Engine | `trading.strategies` | business | quant | `board` |
| Devil's Advocate | `whale_desk.advocate` | business | quant | `board` |
| Base-Rate Skeptic | `whale_desk.base_rate` | business | quant | `board` |
| Liquidity Critic | `whale_desk.liquidity` | business | quant | `board` |
| Resolution-Risk Lawyer | `whale_desk.resolution` | business | quant | `board` |
| Thesis Defender | `whale_desk.thesis` | business | quant | `board` |

## 3. Automations Inventory

| Agent ID | Division | Script | Schedule |
|---|---|---|---|
| `career.jordan` | home | `/opt/data/agentic-os-root/workspace/scripts/jordan_market_review.sh` | `30 10 * * *` |
| `career.priya` | home | `/opt/data/agentic-os-root/workspace/scripts/career_market_search.sh` | `0 10 * * *` |
| `code_audit.cass` | audit | `/opt/data/agentic-os-root/workspace/scripts/code_audit.sh` | `0 3 1,15 * *` |
| `finance.pipeline` | finance | `/opt/data/agentic-os-root/workspace/scripts/finance_weekly_snapshot.sh` | `30 18 * * 0` |
| `petty_cash.scout` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/ui_watcher.sh` | `0 9 * * 1-5` |
| `research.alex` | products-rnd | `/opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh` | `0 4 */2 * *` |
| `storefront.scout` | storefront | `/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh` | `0 8 * * 0` |
| `system.daily_brief` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh` | `0 6 * * *` |
| `system.health_report` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` | `30 22 * * *` |
| `system.iris` | executive | `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh` | `—` |
| `system.sync` | (unassigned) | `/opt/data/agentic-os-root/system/scripts/sync_workspace.py` | `30 21 * * *` |
| `system.vectors` | (unassigned) | `/opt/data/agentic-os-root/system/scripts/ingest_vectors.py` | `0 21 * * *` |
| `system.vera` | executive | `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh` | `*/10 6-14 * * * + 0 0-5,15-23 * * * (heartbeat)` |

