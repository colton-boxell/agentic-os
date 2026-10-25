# GOALS — mercurial_dashboard

## Goal
Provide at-a-glance observability into the agentic OS — agent state, output
freshness, and system health — so the operator can see the whole board without
reading logs.

## The automation loop is "done" when
The dashboard renders current OS/agent state on demand from live data with no
manual refresh. Status: shipped and complete (8-WP swarm, 2026-07-04); this is
observability, not income. Maintain-only — no v2 unless something breaks.

> Amendment 2026-07-12 (Colton): Career Credentials panel added (read-only
> view of career/credentials/ROADMAP.yaml via /api/career/roadmap). The
> maintain-only stance otherwise stands.

> Amendment 2026-07-12 (Colton): Kanban board added as a third center tab —
> read-only view of docs/TODO.md + workspace/*/TODO.md with a dashboard-owned
> column overlay (kanban_state.json); no TODO.md is ever written. The
> maintain-only stance otherwise stands.

> Amendment 2026-08-29 (Colton): Hub tab now renders StreamNet — a layered
> neural-net visualization of OS revenue streams (inputs → agents → outputs)
> in place of the old graphify code constellation. The n8n sub-tab was
> removed in favor of the standalone n8n proxy. The maintain-only stance
> otherwise stands.

> Amendment 2026-09-03 (Colton): Hub tab replaced StreamNet's stream-column
> layout with the pipeline spine — the real daily chain feeds→ren→orion→
> editor→brief→approve→publish→views→revenue, backed by a new `/api/pipeline`
> endpoint, with a DOM HUD for leading indicators (views/GA4/CRM/gates/rules)
> and a 14-day completion grid. Also fixed two data bugs surfaced during that
> work: `/api/streamnet`'s `traffic.ga4` was permanently null (wrong filename
> assumption), and Payhip sale webhooks never reached the revenue ledger. The
> maintain-only stance otherwise stands.
