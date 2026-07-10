# TODO.md — cto_new

## Goal
Ship a deployable Agentic OS Starter Kit on cto.new at $79 CAD. The kit packages the OS's orchestration architecture (Vera scheduler, file bus, RFC lifecycle, guardrails) as a clean, documented, MIT-licensed repo a CTO team can clone and run without personal data or proprietary dependencies.

## Autonomy checklist
- [✓] project.yaml exists
- [✓] GOALS.md present
- [✗] TODO.md present (this file)
- [✗] Agent script exists and executable (cto_new.script_executable: false)
- [✗] Agent scheduled (cto_new.scheduled: false)
- [✗] Output directory configured (cto_new.output_dir: null)
- [✗] Fresh output produced on cadence (cto_new.output_fresh: false)
- [✗] Recent log success (cto_new.log_recent_success: false)
- [✗] SOUL.md present (cto_new.soul_present: false)
- [✓] Agent memory present (cto_new.memory_present: true)

## Next actions
1. Create `workspace/cto_new/kit/` structure with orchestrator, bus, guardrails, gen_org, sync_workspace, board_gateway, example agent
2. Add `hermes_lite.py` (≤60 lines, OpenRouter direct) as inference layer for example agent
3. Write `kit/README.md` (setup in ≤10 steps), `ARCHITECTURE.md`, `CONTRIBUTING.md` (SOUL.md + guardrails)
4. Make agent script executable and register in Agentic OS
5. Add schedule (cron) or mark intentionally null with rationale
6. Verify end-to-end run on clean Python 3.10
7. Create `copy/listing_draft.md` and `copy/linkedin_post.md` for Board approval
8. Log first sale in `data/finance/stream_ledger.csv` (stream: cto_new)

## Blockers
- No agent script exists yet — need to scaffold from orchestrator pattern
- No SOUL.md — agent identity/constitution undefined
- No schedule — cadence decision pending (daily? manual trigger?)
- cto.new listing requires human Board approval and publish step
