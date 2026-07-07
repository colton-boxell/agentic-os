# GOALS — mercurial_dashboard

## Goal
Provide at-a-glance observability into the agentic OS — agent state, output
freshness, and system health — so the operator can see the whole board without
reading logs.

## The automation loop is "done" when
The dashboard renders current OS/agent state on demand from live data with no
manual refresh. Status: shipped and complete (8-WP swarm, 2026-07-04); this is
observability, not income. Maintain-only — no v2 unless something breaks.
