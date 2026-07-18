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
- [x] **ngrok tunnel (interim)** — done 2026-07-13. ngrok v3 + watchdog running as a temporary
      solution. Free-tier URL changes on restart — check `system/logs/ngrok.log` for current URL.
- [ ] **Stable public URL via Hostinger domain** — move off ngrok free tier. Options:
      (A) Cloudflare Tunnel (free, stable subdomain, no open ports) pointed at `localhost:5180`, or
      (B) Hostinger reverse proxy (nginx/Apache vhost on the domain → this container's port).
      Goal: permanent URL that survives ngrok restarts. Once live, remove ngrok from cron and
      kill the watchdog.
