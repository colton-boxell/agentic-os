# GOAL — orchestrator (Vera)

Ensure the agentic OS runs as a coherent whole rather than a collection of independent cron jobs: sense system state, trigger agents when they need to run, diagnose failures before they compound, and synthesize cross-domain insights no single agent can see. Orchestrate toward Tier 1 combined income ($160k–$200k).

## Autonomy Checklist

- ✓ executive.orchestrator script exists and executable at `/opt/data/agentic-os-root/workspace/scripts/orchestrator.sh`
- ✓ executive.orchestrator agent registered in Agentic OS
- ✓ executive.orchestrator scheduled in cron
- ✗ executive.orchestrator output_dir not configured (null)
- ✗ executive.orchestrator output not fresh (output_fresh: false)
- ✗ executive.orchestrator no recent successful log entries (log_recent_success: false)
- ✓ executive.orchestrator soul present
- ✓ executive.orchestrator memory present
- ✓ executive.planner script exists and executable at `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh`
- ✓ executive.planner agent registered in Agentic OS
- ✗ executive.planner NOT scheduled (scheduled: false)
- ✗ executive.planner output_dir not configured (null)
- ✗ executive.planner output not fresh (output_fresh: false)
- ✗ executive.planner no recent successful log entries (log_recent_success: false)
- ✓ executive.planner soul present
- ✓ executive.planner memory present
- ✓ GOALS.md present

## Next Actions

1. Configure output_dir for both executive.orchestrator and executive.planner agents (persist orchestration outputs)
2. Schedule executive.planner in cron (currently unscheduled — required for goal→TODO delegation loop)
3. Verify executive.orchestrator executes successfully and produces fresh output on next cron run
4. Verify executive.planner executes successfully when triggered by Vera
5. Add logging/telemetry to confirm sense→decide→act loop completes each pass
6. Cross-domain insight synthesis: ensure Vera routes distilled findings to agent LEARNINGS and surfaces patterns to daily_brief

## Blockers

- Root-owned .env and jobs.json at /opt/data/cron/ block cron tool access and trading API keys (may affect scheduler modifications)
- No output_dir configured means no persistence of orchestration decisions/rationale
- executive.planner unscheduled breaks the goal→TODO delegation chain
- No recent successful log entries for either agent — first clean run unverified
