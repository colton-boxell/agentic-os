# TODO — grocery_planning

## Goal
Generate a weekly meal plan and a de-duplicated grocery list from the `cuisine` recipe corpus, respecting pantry exclusions and using cached PC Express prices, so weekly food planning is effortless and cost-aware.

## Autonomy checklist
- [✓] project.yaml exists
- [✓] GOALS.md exists
- [✗] TODO.md exists (this file)
- [✗] Agent registered in Agentic OS (agents: {})
- [✗] `generate_plan.py` script exists and is executable
- [✗] `cuisine` recipe corpus available
- [✗] Pantry exclusions data source defined
- [✗] PC Express price cache populated
- [✗] Weekly cron schedule configured
- [✗] End-to-end pipeline produces meal plan + Quick Grocery List on fresh cadence
- [✗] Logs clean on automated run

## Next actions
1. Create `generate_plan.py` with CLI entry point (argparse: --week, --output-dir, --dry-run)
2. Implement recipe selection from `cuisine` corpus (filter by tags, servings, variety)
3. Implement pantry exclusion logic (load pantry list, subtract from ingredient aggregates)
4. Implement PC Express price lookup (read cache, fallback to placeholder, flag missing)
5. Implement grocery list de-duplication and categorization (aisle-aware sort)
6. Write meal plan markdown + Quick Grocery List markdown to output directory
7. Register agent `grocery.planner` in Agentic OS (project: grocery, schedule: weekly)
8. Add cron entry for weekly execution (e.g., Sunday 06:00)
9. Run once manually, verify outputs, check logs

## Blockers
- No blockers currently identified.
