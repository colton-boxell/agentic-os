# TODO — code_audit (Cass)

## Goal
Serve as the internal challenge function for the OS infrastructure: audit the agentic-OS codebase for friction points that impede autonomous agents, inflate token costs, or cause tool-use failures — and surface a ranked list of actionable fixes, no padding.

## Autonomy Checklist
- ✓ Project YAML exists
- ✓ GOALS.md present
- ✓ Agent script exists at `/opt/data/agentic-os-root/workspace/scripts/code_audit.sh`
- ✓ Agent script executable
- ✓ Agent scheduled (cron present)
- ✓ Agent soul present
- ✓ Agent memory present
- ✗ Output directory configured (currently null)
- ✗ Fresh output produced on last run (output_fresh=false)
- ✗ Recent successful log entry (log_recent_success=false)

## Next Actions
1. Define and create `output_dir` for audit artifacts (e.g., `/opt/data/agentic-os-root/workspace/audits/code_audit/`)
2. Run the audit script manually to verify end-to-end execution and produce first fresh output
3. Confirm log shows successful completion; update `log_recent_success` to true
4. Verify findings are routed to relevant agents' LEARNINGSIONINGS via Vera (integration test)
5. Lock in schedule cadence and confirm cron fires without manual trigger

## Blockers
- No output directory configured — script has nowhere to write results
- No verified successful run — pipeline unproven end-to-end
- Vera routing path for LEARNINGS injection untested
