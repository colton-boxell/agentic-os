# TODO — engineering

## Goal

Build and maintain the automation infrastructure, file bus, and guardrail suite that all Agentic OS divisions depend on. Elias Kovac (CTO) owns the technical architecture and approves what enters cron. Ruby Tran enforces the three-times rule — converting repeated actions into `lib/common.sh`-convention scripts. Felix Okafor owns the file bus, guardrail suite, kill switch, and incident response.

## Autonomy checklist

### engineering.lead
- ✗ script_path: null (no script assigned)
- ✗ script_executable: false
- ✗ scheduled: false (no cron entry)
- ✗ output_dir: null
- ✗ output_fresh: false
- ✗ log_recent_success: false
- ✓ soul_present: true
- ✗ memory_present: false

### engineering.automation
- ✗ script_path: null (no script assigned)
- ✗ script_executable: false
- ✗ scheduled: false (no cron entry)
- ✗ output_dir: null
- ✗ output_fresh: false
- ✗ log_recent_success: false
- ✓ soul_present: true
- ✗ memory_present: false

### engineering.platform
- ✗ script_path: null (no script assigned)
- ✗ script_executable: false
- ✗ scheduled: false (no cron entry)
- ✗ output_dir: null
- ✗ output_fresh: false
- ✗ log_recent_success: false
- ✓ soul_present: true
- ✗ memory_present: false

### Division manifest
- ✓ project_yaml: true
- ✓ goals_present: true
- ✗ todo_present: false (this file)

## Next actions

1. Create executable scripts for all three agents (engineering.lead, engineering.automation, engineering.platform) with proper shebang and `lib/common.sh` conventions
2. Register each agent in the manifest with script_path, schedule (or explicit null with rationale), and output_dir
3. Implement file bus at `system/bus/` with schema validation
4. Implement guardrail suite at `system/scripts/guardrails/` (protected sections, TTL sweep, promotion rate limits)
5. Implement kill switch at `system/scripts/guardrails/killswitch.sh` with documentation
6. Configure cron entries for each agent (or document intentional null schedule)
7. Run `gen_org.py` to verify ORG.md shows engineering division with correct reporting lines
8. Produce first incident-response log entry via guardrails
9. File at least one RFC review via bus from another division
10. Document one three-times-rule conversion proposal (engineering.automation)

## Blockers

- No executable scripts exist for any engineering agent
- No cron schedule entries for any engineering agent
- File bus, guardrail suite, and kill switch not yet implemented
- No output directories configured
- No memory persistence initialized for agents
- Root-owned .env and jobs.json may block cron tool access (per memory)
