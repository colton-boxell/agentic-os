# TODO — education

## Goal
Support Colton's electrical apprenticeship studies by maintaining a test bank and generating practice exams for the AIT 3rd Period Electrician course (NAIT A03C0304), with correct topic weightings and answer keys.

## Autonomy checklist
- [✗] Project YAML exists — **true** (verified)
- [✗] GOALS.md present — **true** (verified)
- [✗] TODO.md present — **false** (verified: todo_present: false)
- [✗] Agent registered — **false** (verified: agents: {})
- [✗] build_test_bank.py exists — **unknown** (not verified)
- [✗] generate_exam.py exists — **unknown** (not verified)
- [✗] 3rd_period_electrical source material present — **unknown** (not verified)
- [✗] Pipeline runs end-to-end on schedule — **false** (no agent, no schedule)
- [✗] Output produced on fresh cadence — **false** (no agent, no schedule)
- [✗] Logs clean — **false** (no runs yet)

## Next actions
1. Inventory the `education/` project directory: confirm `build_test_bank.py`, `generate_exam.py`, and `3rd_period_electrical/` source material exist
2. Create or verify both scripts are executable and implement the full pipeline (ingest → bank → weighted exam + answer key)
3. Register an agent in the Agentic OS for this project (e.g., `education.test_bank`)
4. Add a cron schedule (or explicitly set schedule: null if on-demand only)
5. Run the pipeline once manually to verify end-to-end output and clean logs
6. Confirm TODO.md is updated with ✓ for all autonomy checklist items

## Blockers
- No agent registered → no scheduled execution, no log trail
- Source material and script existence unverified → cannot confirm pipeline completeness
- No cron schedule defined → autonomy loop cannot close
