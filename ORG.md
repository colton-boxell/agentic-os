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
  - `code_audit.cass` — Cass → reports to `board` _(deprecated)_

- **cashclaw**
  - `cashclaw.scout` — CashClaw Scout → reports to `board` _(deprecated)_

- **data-products**
  - `permit_data.scout` — Rosa Delgado → reports to `board` _(deprecated)_

- **devops**
  - `hr.curator` — HR Curator → reports to `system.network_coordinator`
  - `hr.registrar` — HR Registrar → reports to `system.network_coordinator`
  - `research.dana` — Dana Kowalski → reports to `system.network_coordinator`
  - `system.health_report` — System Health Sentinel → reports to `system.network_coordinator`
  - `system.medic` — Medic → reports to `system.network_coordinator`
  - `system.network_coordinator` — Ren → reports to `board`

- **engineering**
  - `cto_new` — Elias Kovac (packaging lead), growth.cmo (copy), finance.cfo (ledger) → reports to `eng.lead` _(deprecated)_
  - `eng.automation` — Ruby Tran → reports to `eng.lead`
  - `eng.lead` — Elias Kovac → reports to `board`
  - `eng.platform` — Felix Okafor → reports to `eng.lead`
  - `research.james` — James Okafor → reports to `eng.lead`

- **executive**
  - `system.daily_brief` — Daily Brief Orchestrator → reports to `board`
  - `system.iris` — Iris → reports to `board`
  - `system.sync` — Workspace Sync → reports to `board`
  - `system.vectors` — Vector Ingest → reports to `board`
  - `system.vera` — Vera → reports to `board`

- **finance**
  - `finance.cfo` — CFO → reports to `board`
  - `platform.accounting` — Platform Accounting → reports to `finance.cfo`
  - `research.marcus` — Marcus Reid → reports to `finance.cfo`
  - `research.victoria` — Victoria Chen → reports to `finance.cfo`

- **freelance**
  - `drafting_gigs.scout` — Simone Achebe → reports to `board` _(deprecated)_

- **leadgen**
  - `leadgen_platform.scout` — Nadia Ferro → reports to `board` _(deprecated)_

- **legal**
  - `legal.counsel` — Naomi Reyes → reports to `board`
  - `legal.platform` — Tessa Lin → reports to `legal.counsel`
  - `legal.regulatory` — Owen Marsh → reports to `legal.counsel`

- **products-rnd**
  - `micro_saas.scout` — Theo Reyes → reports to `board` _(deprecated)_
  - `research.synthesis` — Research Synthesis → reports to `board` _(deprecated)_

- **quant**
  - `trading.counsel` — Trading Counsel → reports to `board` _(deprecated)_
  - `trading.intel` — Intelligence Engine → reports to `board` _(deprecated)_
  - `trading.quant` — Quant Engine → reports to `board` _(deprecated)_
  - `trading.risk` — Risk Engine → reports to `board` _(deprecated)_
  - `trading.scanner` — Discovery Engine → reports to `board` _(deprecated)_
  - `trading.strategies` — Strategies Engine → reports to `board` _(deprecated)_
  - `whale_desk.advocate` — Devil's Advocate → reports to `board` _(deprecated)_
  - `whale_desk.base_rate` — Base-Rate Skeptic → reports to `board` _(deprecated)_
  - `whale_desk.liquidity` — Liquidity Critic → reports to `board` _(deprecated)_
  - `whale_desk.resolution` — Resolution-Risk Lawyer → reports to `board` _(deprecated)_
  - `whale_desk.thesis` — Thesis Defender → reports to `board` _(deprecated)_

- **sales**
  - `growth.cmo` — CMO → reports to `board`
  - `research.alex` — Alex Reyes → reports to `growth.cmo`
  - `research.sophia` — Sophia Alvarez → reports to `growth.cmo`
  - `sales.campaigns` — Campaigns → reports to `growth.cmo`
  - `sales.prospector` — Prospector → reports to `growth.cmo`
  - `sales.scout` — Scout → reports to `growth.cmo`
  - `sales.seo` — SEO → reports to `growth.cmo`
  - `website_leads.scout` — Mara Chen → reports to `growth.cmo`

- **secops**
  - `secops.anomaly` — Anomaly → reports to `board`
  - `secops.blast` — Blast → reports to `board`
  - `secops.exfil` — Exfil → reports to `board`
  - `secops.injection` — Injection → reports to `board`
  - `secops.lead` — Lead → reports to `board`

- **storefront**
  - `storefront.scout` — Amazon Storefront Scout → reports to `board` _(deprecated)_

- **trade-services**
  - `trade_consulting.scout` — Owen Baptiste → reports to `board` _(deprecated)_

### home

- **(unassigned)**
  - `contracting.dispatcher` — Theo → reports to `board` _(deprecated)_
  - `contracting.rainmaker` — Grace → reports to `board` _(deprecated)_
  - `contracting.scanner` — Nadia → reports to `board` _(deprecated)_
  - `petty_cash.scout` — Petty Cash Scout → reports to `board` _(retired)_

## 2. Persona Roster

| Persona | Agent ID | Category | Division | Reports To |
|---|---|---|---|---|
| CashClaw Scout | `cashclaw.scout` | business | cashclaw | `board` |
| Cass | `code_audit.cass` | business | audit | `board` |
| Theo | `contracting.dispatcher` | home | (unassigned) | `board` |
| Grace | `contracting.rainmaker` | home | (unassigned) | `board` |
| Nadia | `contracting.scanner` | home | (unassigned) | `board` |
| Elias Kovac (packaging lead), growth.cmo (copy), finance.cfo (ledger) | `cto_new` | business | engineering | `eng.lead` |
| Simone Achebe | `drafting_gigs.scout` | business | freelance | `board` |
| Ruby Tran | `eng.automation` | business | engineering | `eng.lead` |
| Elias Kovac | `eng.lead` | business | engineering | `board` |
| Felix Okafor | `eng.platform` | business | engineering | `eng.lead` |
| CFO | `finance.cfo` | business | finance | `board` |
| CMO | `growth.cmo` | business | sales | `board` |
| HR Curator | `hr.curator` | business | devops | `system.network_coordinator` |
| HR Registrar | `hr.registrar` | business | devops | `system.network_coordinator` |
| Nadia Ferro | `leadgen_platform.scout` | business | leadgen | `board` |
| Naomi Reyes | `legal.counsel` | business | legal | `board` |
| Tessa Lin | `legal.platform` | business | legal | `legal.counsel` |
| Owen Marsh | `legal.regulatory` | business | legal | `legal.counsel` |
| Theo Reyes | `micro_saas.scout` | business | products-rnd | `board` |
| Rosa Delgado | `permit_data.scout` | business | data-products | `board` |
| Petty Cash Scout | `petty_cash.scout` | home | (unassigned) | `board` |
| Platform Accounting | `platform.accounting` | business | finance | `finance.cfo` |
| Alex Reyes | `research.alex` | business | sales | `growth.cmo` |
| Dana Kowalski | `research.dana` | business | devops | `system.network_coordinator` |
| James Okafor | `research.james` | business | engineering | `eng.lead` |
| Marcus Reid | `research.marcus` | business | finance | `finance.cfo` |
| Sophia Alvarez | `research.sophia` | business | sales | `growth.cmo` |
| Research Synthesis | `research.synthesis` | business | products-rnd | `board` |
| Victoria Chen | `research.victoria` | business | finance | `finance.cfo` |
| Campaigns | `sales.campaigns` | business | sales | `growth.cmo` |
| Prospector | `sales.prospector` | business | sales | `growth.cmo` |
| Scout | `sales.scout` | business | sales | `growth.cmo` |
| SEO | `sales.seo` | business | sales | `growth.cmo` |
| Anomaly | `secops.anomaly` | business | secops | `board` |
| Blast | `secops.blast` | business | secops | `board` |
| Exfil | `secops.exfil` | business | secops | `board` |
| Injection | `secops.injection` | business | secops | `board` |
| Lead | `secops.lead` | business | secops | `board` |
| Amazon Storefront Scout | `storefront.scout` | business | storefront | `board` |
| Daily Brief Orchestrator | `system.daily_brief` | business | executive | `board` |
| System Health Sentinel | `system.health_report` | business | devops | `system.network_coordinator` |
| Iris | `system.iris` | business | executive | `board` |
| Medic | `system.medic` | business | devops | `system.network_coordinator` |
| Ren | `system.network_coordinator` | business | devops | `board` |
| Workspace Sync | `system.sync` | business | executive | `board` |
| Vector Ingest | `system.vectors` | business | executive | `board` |
| Vera | `system.vera` | business | executive | `board` |
| Owen Baptiste | `trade_consulting.scout` | business | trade-services | `board` |
| Trading Counsel | `trading.counsel` | business | quant | `board` |
| Intelligence Engine | `trading.intel` | business | quant | `board` |
| Quant Engine | `trading.quant` | business | quant | `board` |
| Risk Engine | `trading.risk` | business | quant | `board` |
| Discovery Engine | `trading.scanner` | business | quant | `board` |
| Strategies Engine | `trading.strategies` | business | quant | `board` |
| Mara Chen | `website_leads.scout` | business | sales | `growth.cmo` |
| Devil's Advocate | `whale_desk.advocate` | business | quant | `board` |
| Base-Rate Skeptic | `whale_desk.base_rate` | business | quant | `board` |
| Liquidity Critic | `whale_desk.liquidity` | business | quant | `board` |
| Resolution-Risk Lawyer | `whale_desk.resolution` | business | quant | `board` |
| Thesis Defender | `whale_desk.thesis` | business | quant | `board` |

## 3. Automations Inventory

| Agent ID | Division | Script | Schedule |
|---|---|---|---|
| `code_audit.cass` | audit | `/opt/data/agentic-os-root/workspace/scripts/code_audit.sh` | `0 8 * * 5` |
| `contracting.rainmaker` | (unassigned) | `/opt/data/agentic-os-root/workspace/contracting/agents/rainmaker/invoke.sh` | `30 8 * * 1` |
| `contracting.scanner` | (unassigned) | `/opt/data/agentic-os-root/workspace/contracting/agents/scanner/invoke.sh` | `0 7 * * *` |
| `petty_cash.scout` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/ui_watcher.sh` | `0 9 * * 1-5` |
| `platform.accounting` | finance | `/opt/data/agentic-os-root/workspace/scripts/platform_pnl_weekly.sh` | `30 18 * * 0` |
| `research.alex` | sales | `/opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh` | `0 4 */2 * *` |
| `sales.campaigns` | sales | `—` | `0 10 * * 0,3` |
| `sales.prospector` | sales | `—` | `0 9 * * 0` |
| `sales.scout` | sales | `—` | `0 8 * * 0` |
| `sales.seo` | sales | `—` | `0 11 * * 0` |
| `storefront.scout` | storefront | `/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh` | `0 8 * * 0` |
| `system.daily_brief` | executive | `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh` | `0 6 * * *` |
| `system.health_report` | devops | `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` | `30 22 * * *` |
| `system.iris` | executive | `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh` | `—` |
| `system.medic` | devops | `/opt/data/agentic-os-root/workspace/scripts/system_medic.sh` | `*/30 * * * *` |
| `system.sync` | executive | `/opt/data/agentic-os-root/system/scripts/sync_workspace.py` | `30 21 * * *` |
| `system.vectors` | executive | `/opt/data/agentic-os-root/system/scripts/ingest_vectors.py` | `0 21 * * *` |
| `system.vera` | executive | `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh` | `*/10 6-14 * * * + 0 0-5,15-23 * * * (heartbeat)` |

