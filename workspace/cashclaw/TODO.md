# CashClaw — TODO

## Goal
Two-phase charter: Phase 1 — score five Board-supplied markets (Moltlaunch, ClawHub, Upwork, Fiverr, MTurk) on five dimensions, deliver CFO-ranked recommendation, obtain Legal compliance note, secure Board ratification; Phase 2 — operate ratified market at automation-first efficiency, first payout logged, one month earnings logged, all external actions Board-gated.

## Autonomy Checklist
- ✓ project_yaml exists
- ✓ goals_present (GOALS.md present)
- ✗ todo_present (no TODO.md present)
- ✗ agent_script_exists (cashclaw.scout.script_path is null)
- ✗ agent_script_executable (script_executable: false)
- ✗ agent_scheduled (scheduled: false)
- ✗ agent_output_dir (output_dir: null)
- ✗ agent_output_fresh (output_fresh: false)
- ✗ agent_log_recent_success (log_recent_success: false)
- ✓ agent_soul_present (soul_present: true)
- ✓ agent_memory_present (memory_present: true)

## Next Actions
1. Create TODO.md (this file) and commit to repo
2. Create cashclaw.scout agent script at `agents/cashclaw/scout.py` with executable bit
3. Implement Phase 1 market-scoring pipeline in scout script:
   - Scrape ≥1 week live data for each candidate market (Moltlaunch, ClawHub, Upwork, Fiverr, MTurk)
   - Score 5 dimensions (Demand, Competition, Automation-friendliness, Payout reliability, Verified liquidity)
   - Emit scored comparison table to `data/cashclaw/phase1/scored_comparison.csv`
   - Emit CFO-ranked recommendation to bus `finance.cfo`
3.5 Request `legal.counsel` compliance note for top-ranked market (crypto rails + ToS)
3.6 Request Board `verdict: approved` via bus gateway
4. Archive Phase 1 artifacts to `data/cashclaw/phase1/`
5. Register agent in Agentic OS (`cashclaw.scout`) with schedule (Phase 1: one-shot; Phase 2: recurring)
5.5 Ensure `cashclaw.scout.soul` and memory are registered in Agentic OS
6. Phase 2 (post-Board approval): implement automation-first execution in ratified market
   - First task execution (Board-approved if account creation required)
   - First payout received → log to `data/cashclaw/earnings.csv`
   - Automation running without manual intervention for routine tasks
   - One full month earnings logged

## Blockers
- No agent script exists (script_path: null, executable: false)
- No schedule registered (scheduled: false)
- No output directory configured (output_dir: null)
- No recent successful run (log_recent_success: false)
- Phase 1 gated on: ≥1 week live scrape per candidate, CFO ranking, Legal compliance note, Board verdict: approved
- Phase 2 gated on Board approval + Legal note + Engineering/Internal Audit review of open-source CashClaw connector before any wallet/contract interaction
- Legal counsel (Naomi Reyes) and legal.regulatory (Owen Marsh) / legal.platform (Tessa Lin) notes required before Board ratification
- Enterprise platforms (ServiceNow, Copilot Studio, UiPath, Azure AI Foundry, Aisera, LuMay) explicitly out of scope for Phase 1
