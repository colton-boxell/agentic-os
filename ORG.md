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

- **devops**
  - `devops.archivist` — Vector Ingest → reports to `devops.network_coordinator`
  - `devops.medic` — Medic → reports to `devops.network_coordinator`
  - `devops.network_coordinator` — Ren → reports to `board`
  - `devops.registrar` — HR Registrar → reports to `devops.network_coordinator`
  - `devops.sentinel` — System Health Sentinel → reports to `devops.network_coordinator`

- **engineering**
  - `engineering.automation` — Ruby Tran → reports to `engineering.lead`
  - `engineering.editor` — James Okafor → reports to `engineering.lead`
  - `engineering.lead` — Elias Kovac → reports to `board`
  - `engineering.platform` — Felix Okafor → reports to `engineering.lead`

- **executive**
  - `executive.chief_of_staff` — Daily Brief Orchestrator → reports to `board`
  - `executive.orchestrator` — Vera → reports to `board`
  - `executive.planner` — Iris → reports to `board`

- **finance**
  - `finance.cfo` — CFO → reports to `board`
  - `finance.controller` — Platform Accounting → reports to `finance.cfo`

- **legal**
  - `legal.compliance` — Tessa Lin → reports to `legal.counsel`
  - `legal.counsel` — Naomi Reyes → reports to `board`

- **sales**
  - `sales.analyst` — Scout → reports to `sales.cmo`
  - `sales.campaigns` — Campaigns → reports to `sales.cmo`
  - `sales.cmo` — CMO → reports to `board`
  - `sales.leadgen` — Mara Chen → reports to `sales.cmo`
  - `sales.prospector` — Prospector → reports to `sales.cmo`
  - `sales.seo` — SEO → reports to `sales.cmo`
  - `sales.social` — Alex Reyes → reports to `sales.cmo`

- **secops**
  - `secops.anomaly` — Anomaly → reports to `board`
  - `secops.blast` — Blast → reports to `board`
  - `secops.exfil` — Exfil → reports to `board`
  - `secops.injection` — Injection → reports to `board`
  - `secops.lead` — Lead → reports to `board`

## 2. Persona Roster

| Persona | Agent ID | Category | Division | Reports To |
|---|---|---|---|---|
| Vector Ingest | `devops.archivist` | business | devops | `devops.network_coordinator` |
| Medic | `devops.medic` | business | devops | `devops.network_coordinator` |
| Ren | `devops.network_coordinator` | business | devops | `board` |
| HR Registrar | `devops.registrar` | business | devops | `devops.network_coordinator` |
| System Health Sentinel | `devops.sentinel` | business | devops | `devops.network_coordinator` |
| Ruby Tran | `engineering.automation` | business | engineering | `engineering.lead` |
| James Okafor | `engineering.editor` | business | engineering | `engineering.lead` |
| Elias Kovac | `engineering.lead` | business | engineering | `board` |
| Felix Okafor | `engineering.platform` | business | engineering | `engineering.lead` |
| Daily Brief Orchestrator | `executive.chief_of_staff` | business | executive | `board` |
| Vera | `executive.orchestrator` | business | executive | `board` |
| Iris | `executive.planner` | business | executive | `board` |
| CFO | `finance.cfo` | business | finance | `board` |
| Platform Accounting | `finance.controller` | business | finance | `finance.cfo` |
| Tessa Lin | `legal.compliance` | business | legal | `legal.counsel` |
| Naomi Reyes | `legal.counsel` | business | legal | `board` |
| Scout | `sales.analyst` | business | sales | `sales.cmo` |
| Campaigns | `sales.campaigns` | business | sales | `sales.cmo` |
| CMO | `sales.cmo` | business | sales | `board` |
| Mara Chen | `sales.leadgen` | business | sales | `sales.cmo` |
| Prospector | `sales.prospector` | business | sales | `sales.cmo` |
| SEO | `sales.seo` | business | sales | `sales.cmo` |
| Alex Reyes | `sales.social` | business | sales | `sales.cmo` |
| Anomaly | `secops.anomaly` | business | secops | `board` |
| Blast | `secops.blast` | business | secops | `board` |
| Exfil | `secops.exfil` | business | secops | `board` |
| Injection | `secops.injection` | business | secops | `board` |
| Lead | `secops.lead` | business | secops | `board` |

## 3. Automations Inventory

| Agent ID | Division | Script | Schedule |
|---|---|---|---|
| `devops.archivist` | devops | `/opt/data/agentic-os-root/system/scripts/ingest_vectors.py` | `0 21 * * *` |
| `devops.medic` | devops | `/opt/data/agentic-os-root/workspace/scripts/system_medic.sh` | `*/30 * * * *` |
| `devops.registrar` | devops | `/opt/data/agentic-os-root/system/scripts/sync_workspace.py` | `30 21 * * *` |
| `devops.sentinel` | devops | `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` | `30 22 * * *` |
| `executive.chief_of_staff` | executive | `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh` | `0 6 * * *` |
| `executive.orchestrator` | executive | `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh` | `*/10 6-14 * * * + 0 0-5,15-23 * * * (heartbeat)` |
| `executive.planner` | executive | `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh` | `—` |
| `finance.controller` | finance | `/opt/data/agentic-os-root/workspace/scripts/platform_pnl_weekly.sh` | `30 18 * * 0` |
| `sales.analyst` | sales | `—` | `0 8 * * 0` |
| `sales.campaigns` | sales | `—` | `0 10 * * 0,3` |
| `sales.prospector` | sales | `—` | `0 9 * * 0` |
| `sales.seo` | sales | `—` | `0 11 * * 0` |
| `sales.social` | sales | `/opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh` | `0 4 */2 * *` |

