# TODO.md — network_coordinator

## Goal
Be the relay layer between every agent and every external API: check payload size and chunk for MTU compliance, queue and prioritize requests so agents don't hammer the same provider, and absorb rate-limit/budget pushback with backoff and retry — so the OpenRouter budget-cap blackout of June 2026 never recurs.

## Autonomy checklist
- ✗ project.yaml present — **true**
- ✗ GOALS.md present — **true**
- ✗ TODO.md present — **false** (this file)
- ✗ Agent script exists — **false** (script_path: null)
- ✗ Agent script executable — **false**
- ✗ Agent scheduled — **false**
- ✗ Output directory configured — **false** (output_dir: null)
- ✗ Output fresh on cadence — **false**
- ✗ Recent log success — **false**
- ✓ Agent soul present — **true**
- ✓ Agent memory present — **true**

## Next actions
1. Create the network_coordinator Python script (entrypoint) with MTU chunking, priority queue, budget-aware throttling, backoff/retry, and state-file persistence
2. Make script executable and verify it runs without error
3. Register the script path in agent config (devops.network_coordinator.script_path)
4. Add a schedule entry (cron or systemd timer) for the automation loop, or mark schedule as intentionally null with rationale
5. Configure output_dir and log directory and verify fresh output appears on each run
6. Verify clean logs (no errors, no silently dropped tasks) over multiple cycles
7. Test end-to-end: agent API call → Ren queue → external API → response → agent receives result with only slight delay

## Blockers
- No executable script exists; all automation depends on writing it first
- Agent not scheduled; no recurring run until cron/timer added
- No output directory; observability gap until configured
