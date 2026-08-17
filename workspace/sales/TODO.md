# GOAL — Sales Division

Establish an autonomous sales funnel that discovers ICP-matched opportunities in the market for existing OS product streams, scores and packages them, and passes qualified leads to product and engineering staff with confidence signals and actionable next steps.

## Autonomy Checklist

- [✓] Project YAML exists (`project.yaml`)
- [✓] GOALS.md present
- [✗] TODO.md present (this file creates it)
- [✗] All agents have executable scripts (`script_executable: true`)
  - sales.analyst: script_path=null, script_executable=false
  - sales.prospector: script_path=null, script_executable=false
  - sales.campaigns: script_path=null, script_executable=false
  - sales.seo: script_path=null, script_executable=false
- [✓] All agents scheduled (`scheduled: true`)
- [✗] All agents have configured output directories (`output_dir` not null)
  - All four agents: output_dir=null
- [✗] All agents produce fresh outputs on cadence (`output_fresh: true`)
  - All four agents: output_fresh=false
- [✗] All agents have clean recent logs (`log_recent_success: true`)
  - sales.analyst: false
  - sales.prospector: true
  - sales.campaigns: false
  - sales.seo: false
- [✗] All agents have soul files (`soul_present: true`)
  - All four agents: false
- [✗] All agents have memory initialized (`memory_present: true`)
  - All four agents: false

## Next Actions (ordered path to end-to-end autonomy)

1. Create executable entry scripts for all four agents (scout, prospector, campaigns, seo) with proper shebangs and permissions
2. Configure output directories in agent configs: `data/sales/markets/`, `data/sales/leads/`, `data/sales/campaigns/`, `data/sales/seo/`
3. Implement Vera rules for pipeline schedule: market scan → lead gen → campaign drafts
4. Write soul files for each agent defining purpose, triggers, and contracts
5. Initialize agent memory stores (empty JSON or baseline context)
6. Verify Scout writes first `market_brief_*.json` to `data/sales/markets/`
7. Verify Prospector writes first `leads_*.json` with ≥1 high-fit lead to `data/sales/leads/`
8. Verify Campaigns writes first `campaign_brief_*.json` to `data/sales/campaigns/`
9. Verify handoff bus message delivered to `engineering.lead` or `sales.cmo`
10. Verify Vera rules fire correctly and appear in `vera.log`

## Blockers

- No agent scripts exist — all `script_path: null` and `script_executable: false`
- No output directories configured — all `output_dir: null`
- No soul files or memory stores for any agent
- Vera rules for sales pipeline not yet implemented
- Handoff bus integration to `engineering.lead`/`sales.cmo` not built
