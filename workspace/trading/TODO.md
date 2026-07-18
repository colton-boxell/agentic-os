# REACTIVATION FIXES
<!-- human-authored 2026-07-10 — do not overwrite with Iris pass -->

Three items required to reactivate the operational stack (quant/scanner/risk/intel).
Agents were deprecated during the July 2026 OS migration, not on merit. Code is intact.

- [ ] **1. Wash trade bug** *(DONE 2026-07-10)* — `quant/strategy.py`: added
  `_cancel_open_orders(sym)` called before every `execute_signals` submission. Cancels
  any pending open order for the symbol before placing a new one. Fixes the KO stuck-short
  loop (84 consecutive `potential wash trade detected` rejections, order
  `d31bf0fd-aab3-4d3c-99b4-69b61d914410`).

- [ ] **2. Scanner lookback mismatch** — Re-run `scanner/scanner.py` with `--lookback 90`
  (change `LOOKBACK_DAYS = 500` → `90` in scanner.py). Current `discovered_pairs.json` is
  from 2026-06-14 (500-day scan); most pairs show p>0.4 in the live 60-day validation
  window, so no signals fire. A 90-day scan will yield pairs that stay cointegrated in the
  live window. File is stale anyway (>7 days old) — rescan required before restart.

- [ ] **3. Manifest paths + cron reinstall** — All six trading agents have `script_path=null`
  and `scheduled=false` in the manifest after the July migration. Update each agent's
  `invoke.script` to `workspace/trading/run_cycle.sh` and restore the cron entry:
  `*/5 7-13 * * 1-5 /opt/data/agentic-os-root/workspace/trading/run_cycle.sh`
  (Mon–Fri 07:00–13:55 MDT). Also flip agent `status` from `deprecated` → `active` in
  `system/manifest.json`.

---

# GOAL
Operate a disciplined, data-driven statistical-arbitrage system on Alpaca paper capital: compound through mean-reversion trades on cointegrated equity pairs where every signal is quantitatively justified and every position is risk-bounded — building the operational knowledge to deploy real capital safely. Alpha from statistical edge, not prediction.

The automation loop is "done" when the scanner keeps a fresh (<7 day) cointegrated pair universe, signals fire only past cointegration/half-life/regime screens with risk limits and sentiment veto enforced, and paper trades execute and log performance end-to-end — and the edge is validated on the performance log before any real capital is considered.

# AUTONOMY CHECKLIST
- ✓ Project YAML exists
- ✓ GOALS.md present
- ✓ TODO.md present
- ✗ trading.counsel: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.counsel: scheduled (fact: scheduled=false)
- ✗ trading.counsel: output directory configured (fact: output_dir=null)
- ✗ trading.counsel: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.counsel: recent log success (fact: log_recent_success=false)
- ✗ trading.quant: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.quant: scheduled (fact: scheduled=false)
- ✗ trading.quant: output directory configured (fact: output_dir=null)
- ✗ trading.quant: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.quant: recent log success (fact: log_recent_success=false)
- ✗ trading.risk: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.risk: scheduled (fact: scheduled=false)
- ✗ trading.risk: output directory configured (fact: output_dir=null)
- ✗ trading.risk: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.risk: recent log success (fact: log_recent_success=false)
- ✗ trading.intel: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.intel: scheduled (fact: scheduled=false)
- ✗ trading.intel: output directory configured (fact: output_dir=null)
- ✗ trading.intel: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.intel: recent log success (fact: log_recent_success=false)
- ✗ trading.scanner: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.scanner: scheduled (fact: scheduled=false)
- ✗ trading.scanner: output directory configured (fact: output_dir=null)
- ✗ trading.scanner: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.scanner: recent log success (fact: log_recent_success=false)
- ✗ trading.strategies: script executable (fact: script_path=null, script_executable=false)
- ✗ trading.strategies: scheduled (fact: scheduled=false)
- ✗ trading.strategies: output directory configured (fact: output_dir=null)
- ✗ trading.strategies: output fresh on cadence (fact: output_fresh=false)
- ✗ trading.strategies: recent log success (fact: log_recent_success=false)

# NEXT ACTIONS
1. Create executable entry scripts for all six agents (trading.counsel, trading.quant, trading.risk, trading.intel, trading.scanner, trading.strategies) with proper shebang, argument parsing, and structured JSON logging.
2. Implement core scanner logic: cointegrated pair universe refresh (<7 days), half-life estimation, regime detection, sentiment veto integration.
3. Implement quant signal generation: mean-reversion entry/exit rules, position sizing with Kelly fraction, cointegration/half-life/regime screens.
4. Implement risk engine: position limits, exposure caps, daily loss limit, kill switches, paper trade simulation with slippage model.
5. Implement intel layer: news/sentiment fetch, veto logic, correlation regime monitoring.
6. Implement strategies registry: pair selection, parameter versioning, backtest harness.
7. Wire agents into Agentic OS: register scripts in project.yaml, configure output directories under agentic-os-root/data/trading/, ensure logs write to agentic-os-root/system/logs/trading.log.
8. Add cron schedule: */5 07–13 Mon–Fri via run_cycle.sh (or equivalent) for end-to-end cycle execution.
9. Verify fresh output on cadence: cointegrated universe CSV, signals JSONL, fills JSONL, risk metrics JSON, performance log.
10. Validate edge on paper performance log before any real-capital consideration.

# BLOCKERS
- No executable scripts exist for any trading agent (all script_path=null, script_executable=false).
- No agents are scheduled (all scheduled=false).
- No output directories configured (all output_dir=null).
- No recent log success recorded (all log_recent_success=false).
- Memory absent for trading.counsel (memory_present=false) — may need soul hydration.
- Prediction-market arbitrage spec in current TODO describes a separate strategy directory structure not yet created; requires decision on whether to pursue stat-arb (GOAL) or prediction-market arb (current TODO) first.
