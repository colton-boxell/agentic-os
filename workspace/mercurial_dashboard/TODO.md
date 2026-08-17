# TODO — mercurial_dashboard

## Goal
Provide at-a-glance observability into the agentic OS — agent state, output freshness, and system health — so the operator can see the whole board without reading logs.

## Autonomy checklist
- ✓ project.yaml exists — project metadata present
- ✓ GOALS.md exists — goal documented
- ✓ Pipeline shipped and complete (8-WP swarm, 2026-07-04) — end-to-end automation runs
- ✗ agents registered — agents object is empty ({}), no agent registration found
- ✗ schedule present — no cron/schedule configuration detected for recurring runs
- ✗ output produced on fresh cadence — no evidence of recent output generation

## Next actions
1. Register dashboard agent in agentic OS (agent yaml under agents/)
2. Add cron schedule entry for periodic dashboard generation (e.g., every 5–15 min)
3. Verify agent produces output artifact on each run (HTML/JSON/markdown)
4. Confirm logs show clean execution on fresh cadence

## Blockers
- No agent registration → dashboard not discoverable by OS scheduler
- No schedule → no autonomous execution cadence
- Empty agents config → cannot verify end-to-end autonomy

## Pending ops
- [x] **Alerts tab** — 2026-07-23. Surface `system/vera/state.json` triggers_issued (esp.
      `failure_diagnosis` escalations from engineering.platform's incident-response logic in
      `vera_workflows.py`) and MEMORY.md "Failure Diagnosis" entries as a graphical tab —
      status per agent, deterministic-vs-escalated, links to the Telegram alert. Deferred as
      a larger investment; for now escalation is Telegram-only (see
      `system/scripts/vera_workflows.py::failure_diagnosis` / `_DETERMINISTIC_FIXES`).
- [x] **ngrok tunnel (interim)** — done 2026-07-13. ngrok v3 + watchdog running as a temporary
      solution. Free-tier URL changes on restart — check `system/logs/ngrok.log` for current URL.
- [ ] **Stable public URL via Hostinger domain** — move off ngrok free tier. Options:
      (A) Cloudflare Tunnel (free, stable subdomain, no open ports) pointed at `localhost:5180`, or
      (B) Hostinger reverse proxy (nginx/Apache vhost on the domain → this container's port).
      Goal: permanent URL that survives ngrok restarts. Once live, remove ngrok from cron and
      kill the watchdog.
- [x] **Neural Hub: graphify agent IDs don't map to manifest agent IDs** — 2026-08-01. The
      new graph-constellation hub (`src/components/hub/GraphHub/`, merged from the graphify
      prototype) can't wire node selection into the dashboard's `selectedAgentId` store field.
      graphify's semantic extraction invents its own per-script agent IDs (e.g.
      `workspace_scripts_career_market_search_sh_priya_agent`), which only matched the
      manifest's canonical IDs (e.g. `career.priya`) on 3 of 106 nodes when checked by
      automation-script basename. Real-time activity pulses have the same gap — they fall
      back to a synthetic ticker almost all the time instead of lighting up on actual log
      activity. Fix needs either an ID-mapping annotation on graphify's side or a join key
      added to `system/manifest.json`; until then, hub selection stays local UI state only.
