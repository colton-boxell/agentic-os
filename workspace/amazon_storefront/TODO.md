# Goal— Amazon Storefront

Ship one profitable FBA listing (real margin math clearing FBA fees) or park the project by the decision gate. The automation loop is "done" when storefront.scout produces a weekly shortlist with verified margins end-to-end on its cron with no manual step.

<!-- human-locked -->
HUMAN NOTE 4711: park-by date is 2026-07-18. DO NOT REGENERATE THIS LINE.
<!-- /human-locked -->

## Autonomy checklist

- ✓ Project YAML exists (project_yaml: true)
- ✓ GOALS.md present (goals_present: true)
- ✓ TODO.md present (todo_present: true)
- ✓ Agent storefront.scout registered (soul_present: true, memory_present: true)
- ✓ Script exists at /opt/data/agentic-os-root/workspace/scripts/amazon_storefront.sh (script_path present)
- ✓ Script executable (script_executable: true)
- ✓ Scheduled on cron (scheduled: true)
- ✗ No output directory configured (output_dir: null)
- ✗ No fresh output on cadence (output_fresh: false)
- ✗ Logs show recent success (log_recent_success: false)

## Next actions

1. Create output_dir for storefront.scout (e.g. /opt/data/agentic-os-root/workspace/outputs/amazon_storefront/) and wire it into the agent config
2. Verify script writes structured output (JSON/CSV) to output_dir with margin math per candidate
3. Add cron job or verify existing schedule triggers weekly shortlist generation
4. Run one full cycle manually; confirm output_fresh becomes true and margins clear FBA fees
5. If margins never clear after 3-4 weeks of data add decision gate to park project

## Blockers

- output_dir not configured — agent has no output captured
- No verified margin math in output yet — cannot confirm profitability
- Decision gate criteria not formalized (when to park vs. continue)
- log_recent_success false — need clean log history

'Done' for this project = pipeline runs end-to-end on its own: script executable, agent registered, schedule present (or intentionally null), output produced on a fresh cadence, logs clean.
