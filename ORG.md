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

### home

- **(unassigned)**
  - `career.dana` — Dana Hill → reports to `board`
  - `career.jordan` — Jordan Walsh → reports to `board`
  - `career.marcus` — Marcus Lee → reports to `board`
  - `career.priya` — Priya Sharma → reports to `board`
  - `career.sam` — Sam Reyes → reports to `board`
  - `code_audit.cass` — Cass → reports to `board`
  - `finance.pipeline` — Finance Pipeline → reports to `board`
  - `petty_cash.scout` — Petty Cash Scout → reports to `board`
  - `research.alex` — Alex Reyes → reports to `board`
  - `research.dana` — Dana Kowalski → reports to `board`
  - `research.james` — James Okafor → reports to `board`
  - `research.marcus` — Marcus Reid → reports to `board`
  - `research.sophia` — Sophia Alvarez → reports to `board`
  - `research.synthesis` — research.synthesis → reports to `board`
  - `research.victoria` — Victoria Chen → reports to `board`
  - `storefront.scout` — Amazon Storefront Scout → reports to `board`
  - `system.daily_brief` — Daily Brief Orchestrator → reports to `board`
  - `system.health_report` — System Health Sentinel → reports to `board`
  - `system.iris` — Iris — Planner → reports to `board`
  - `system.network_coordinator` — Ren (Network Coordinator) → reports to `board`
  - `system.sync` — Workspace Sync → reports to `board`
  - `system.vectors` — Vector Ingest → reports to `board`
  - `system.vera` — Vera → reports to `board`
  - `trading.counsel` — Trading Counsel → reports to `board` _(deprecated)_
  - `trading.intel` — Intelligence Engine → reports to `board` _(deprecated)_
  - `trading.quant` — Quant Engine → reports to `board` _(deprecated)_
  - `trading.risk` — Risk Engine → reports to `board` _(deprecated)_
  - `trading.scanner` — Discovery Engine → reports to `board` _(deprecated)_
  - `trading.strategies` — Strategies Engine → reports to `board` _(deprecated)_

## 2. Persona Roster

| Persona | Agent ID | Category | Division | Reports To |
|---|---|---|---|---|
| Dana Hill | `career.dana` | home | (unassigned) | `board` |
| Jordan Walsh | `career.jordan` | home | (unassigned) | `board` |
| Marcus Lee | `career.marcus` | home | (unassigned) | `board` |
| Priya Sharma | `career.priya` | home | (unassigned) | `board` |
| Sam Reyes | `career.sam` | home | (unassigned) | `board` |
| Cass | `code_audit.cass` | home | (unassigned) | `board` |
| Finance Pipeline | `finance.pipeline` | home | (unassigned) | `board` |
| Petty Cash Scout | `petty_cash.scout` | home | (unassigned) | `board` |
| Alex Reyes | `research.alex` | home | (unassigned) | `board` |
| Dana Kowalski | `research.dana` | home | (unassigned) | `board` |
| James Okafor | `research.james` | home | (unassigned) | `board` |
| Marcus Reid | `research.marcus` | home | (unassigned) | `board` |
| Sophia Alvarez | `research.sophia` | home | (unassigned) | `board` |
| research.synthesis | `research.synthesis` | home | (unassigned) | `board` |
| Victoria Chen | `research.victoria` | home | (unassigned) | `board` |
| Amazon Storefront Scout | `storefront.scout` | home | (unassigned) | `board` |
| Daily Brief Orchestrator | `system.daily_brief` | home | (unassigned) | `board` |
| System Health Sentinel | `system.health_report` | home | (unassigned) | `board` |
| Iris — Planner | `system.iris` | home | (unassigned) | `board` |
| Ren (Network Coordinator) | `system.network_coordinator` | home | (unassigned) | `board` |
| Workspace Sync | `system.sync` | home | (unassigned) | `board` |
| Vector Ingest | `system.vectors` | home | (unassigned) | `board` |
| Vera | `system.vera` | home | (unassigned) | `board` |
| Trading Counsel | `trading.counsel` | home | (unassigned) | `board` |
| Intelligence Engine | `trading.intel` | home | (unassigned) | `board` |
| Quant Engine | `trading.quant` | home | (unassigned) | `board` |
| Risk Engine | `trading.risk` | home | (unassigned) | `board` |
| Discovery Engine | `trading.scanner` | home | (unassigned) | `board` |
| Strategies Engine | `trading.strategies` | home | (unassigned) | `board` |

## 3. Automations Inventory

| Agent ID | Division | Script | Schedule |
|---|---|---|---|
| `career.jordan` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/jordan_market_review.sh` | `30 10 * * *` |
| `career.priya` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/career_market_search.sh` | `0 10 * * *` |
| `code_audit.cass` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/code_audit.sh` | `0 3 1,15 * *` |
| `finance.pipeline` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/finance_weekly_snapshot.sh` | `30 18 * * 0` |
| `petty_cash.scout` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/ui_watcher.sh` | `0 9 * * 1-5` |
| `research.alex` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh` | `0 4 */2 * *` |
| `storefront.scout` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh` | `0 8 * * 0` |
| `system.daily_brief` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh` | `0 6 * * *` |
| `system.health_report` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` | `30 22 * * *` |
| `system.iris` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh` | `—` |
| `system.sync` | (unassigned) | `/opt/data/agentic-os-root/system/scripts/sync_workspace.py` | `30 21 * * *` |
| `system.vectors` | (unassigned) | `/opt/data/agentic-os-root/system/scripts/ingest_vectors.py` | `0 21 * * *` |
| `system.vera` | (unassigned) | `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh` | `*/10 6-14 * * * + 0 0-5,15-23 * * * (heartbeat)` |

