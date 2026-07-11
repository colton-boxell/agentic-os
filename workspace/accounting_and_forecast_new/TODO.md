# TODO — accounting_and_forecast_new

## Goal
Gain complete visibility and control over personal finances through automated aggregation, categorization, and analysis of financial data from every source (bank statements, credit cards, loans) — turning raw documents into actionable insight that supports intentional money management. The automation loop is "done" when the weekly pipeline ingests any new statements, categorizes transactions, and emits an up-to-date balance sheet, cash-flow view, and per-stream P&L on its cron with no manual step — and the per-stream revenue ledger the portfolio depends on is populated automatically.

## Autonomy checklist
- ✓ project.yaml exists
- ✓ GOALS.md present
- ✗ TODO.md present (this file)
- ✓ finance.pipeline agent registered (soul present)
- ✓ finance.pipeline script executable at /opt/data/agentic-os-root/workspace/scripts/finance_weekly_snapshot.sh
- ✓ finance.pipeline scheduled (cron present)
- ✗ finance.pipeline output_dir configured (currently null)
- ✗ finance.pipeline output fresh on cadence (output_fresh: false)
- ✗ finance.pipeline recent log success (log_recent_success: false)
- ✗ finance.pipeline agent memory initialized (memory_present: false)

## Next actions
1. Define and configure `output_dir` for finance.pipeline so weekly artifacts have a stable destination
2. Run the pipeline once manually to verify end-to-verify end-to-end execution and produce first fresh output
3. Confirm cron log shows successful run (log_recent_success → true)
4. Initialize agent memory for finance.pipeline (memory_present → true)
5. Verify per-stream revenue ledger is populated in output artifacts

## Blockers
- output_dir is null — pipeline has nowhere to write artifacts
- No fresh output yet — cannot confirm categorization, balance sheet, cash-flow, or P&L emission
- No recent log success — cron may be failing silently or not executing the agent logic
- Agent memory absent — no persistent context for the pipeline agent across runs
