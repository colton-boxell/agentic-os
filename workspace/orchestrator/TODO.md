# GOAL — orchestrator (Vera)

Ensure the agentic OS runs as a coherent whole rather than a collection of independent cron jobs: sense system state, trigger agents when they need to run, diagnose failures before they compound, and synthesize cross-domain insights no single agent can see. Orchestrate toward Tier 1 combined income ($160k–$200k).

## Autonomy Checklist

- ✓ system.vera script exists and executable at `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh`
- ✓ system.vera agent registered in Agentic OS
- ✓ system.vera scheduled in cron
- ✗ system.vera output_dir not configured (null)
- ✗ system.vera output not fresh (output_fresh: false)
- ✗ system.vera no recent successful log entries (log_recent_success: false)
- ✓ system.vera soul present
- ✓ system.vera memory present
- ✓ system.iris script exists and executable at `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh`
- ✓ system.iris agent registered in Agentic OS
- ✗ system.iris NOT scheduled (scheduled: false)
- ✗ system.iris output_dir not configured (null)
- ✗ system.iris output not fresh (output_fresh: false)
- ✗ system.iris no recent successful log entries (log_recent_success: false)
- ✓ system.iris soul present
- ✓ system.iris memory present
- ✓ GOALS.md present

## Next Actions

1. Configure output_dir for both system.vera and system.iris agents (persist orchestration outputs)
2. Schedule system.iris in cron (currently unscheduled — required for goal→TODO delegation loop)
3. Verify system.vera executes successfully and produces fresh output on next cron run
4. Verify system.iris executes successfully when triggered by Vera
5. Add logging/telemetry to confirm sense→decide→act loop completes each pass
6. Cross-domain insight synthesis: ensure Vera routes distilled findings to agent LEARNINGS and surfaces patterns to daily_brief

## Blockers

- Root-owned .env and jobs.json at /opt/data/cron/ block cron tool access and trading API keys (may affect scheduler modifications)
- No output_dir configured means no persistence of orchestration decisions/rationale
- system.iris unscheduled breaks the goal→TODO delegation chain
- No recent successful log entries for either agent — first clean run unverified
