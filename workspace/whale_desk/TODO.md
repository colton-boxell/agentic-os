# Whale Desk — TODO.md

## Goal

Paper-only Polymarket prediction-market desk. Build a verifiable track record (≥25 resolved trades, positive ROI after simulated slippage, Alberta compliance note) before any live-capital discussion. Five stakeholder personas deliberate every trade; promotion to live capital requires unanimous Board approval via bus gateway.

---

## Autonomy Checklist

| Item | Status | Fact |
|------|--------|------|
| Project YAML exists | ✓ | project_yaml: true |
| GOALS.md present | ✓ | goals_present: true |
| TODO.md present | ✗ | todo_present: false |
| All 5 stakeholder personas registered | ✓ | 5 agents with soul_present: true |
| `scripts/scrape_leaderboard.sh` exists & executable | ✗ | script_path: null, script_executable: false |
| `scripts/filter_whales.py` exists, executable, fixture tests pass | ✗ | script_path: null, script_executable: false |
| `data/whale_desk/paper_ledger.csv` exists with header | ✗ | output_dir: null, output_fresh: false |
| All 5 agents registered & scheduled | ✗ | scheduled: false for all 5 agents |
| Agent scripts executable & wired to output dirs | ✗ | script_executable: false, output_dir: null for all |
| Agents produce fresh output on schedule | ✗ | output_fresh: false, log_recent_success: false for all |
| Agent memory/souls hydrated | ✗ | memory_present: false for all 5 agents |
| Phase 1 infrastructure complete | ✗ | 3/4 Phase 1 checkboxes unchecked |
| Phase 2 paper track record started | ✗ | 0/25 resolved trades, ROI not measured |
| Phase 3 Board gate satisfied | ✗ | 0/5 promotion criteria met |

---

## Next Actions (Ordered Path to End-to-End Autonomy)

1. **Create project scaffolding**
   - [ ] `scripts/scrape_leaderboard.sh` stub (executable, post-swarm Ren integration point)
   - [ ] `scripts/filter_whales.py` scaffold with fixture test harness
   - [ ] `data/whale_desk/paper_ledger.csv` with header row (trade_id, whale_id, market, side, size, entry_px, exit_px, slippage_bps, pnl, resolved_ts, status)

2. **Wire all 5 agents for autonomous execution**
   - [ ] `whale_desk.base_rate` — script_path, executable, output_dir, schedule
   - [ ] `whale_desk.liquidity` — script_path, executable, output_dir, schedule
   - [ ] `whale_desk.resolution` — script_path, executable, output_dir, schedule
   - [ ] `whale_desk.thesis` — script_path, executable, output_dir, schedule
   - [ ] `whale_desk.advocate` — script_path, executable, output_dir, schedule

3. **Hydrate agent memory & souls**
   - [ ] Populate memory for each agent (strategy params, filter thresholds, resolution rules, thesis templates, advocacy templates)

4. **Implement & test pipeline scripts**
   - [ ] `scrape_leaderboard.sh` fetches Polymarket leaderboard, writes raw JSON to data/
   - [ ] `filter_whales.py` reads raw, applies filters, writes whale shortlist, passes fixture tests
   - [ ] `paper_ledger.csv` append logic implemented in resolution agent

5. **Run end-to-end paper trade cycle**
   - [ ] Scrape → Filter → Thesis → Advocate → Resolution → Ledger append
   - [ ] Verify ≥1 resolved paper trade logged with slippage & PnL

6. **Accumulate paper track record**
   - [ ] Run daily until ≥25 resolved trades in ledger
   - [ ] Compute ROI after simulated slippage; confirm positive

7. **Legal & Board gate**
   - [ ] Owen Marsh (legal.counsel) files Alberta compliance note
   - [ ] Board promotion request submitted via bus gateway
   - [ ] Board written approval + bankroll cap documented

---

## Blockers

- No executable scripts exist for any agent or pipeline step
- No scheduled agents — pipeline cannot run autonomously
- No output directories configured — no data persistence path
- No agent memory — personas have no persistent strategy state
- No paper ledger file — zero trades recorded
- Legal compliance note not started (Owen Marsh agent memory empty)
- Board gateway integration not implemented
- All 5 promotion criteria unmet (0/5)
