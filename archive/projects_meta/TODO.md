# TODO — Agentic OS

## Completed 2026-06-27

### daily_brief.sh
- [x] All 7 sections always appear (stubs fill in when data is missing): 📅 Meals 🏋 Career 💰 Trading 🛒 Storefront 📱 Social ⚙️ System
- [x] TRADING_CONTENT wired into Hermes prompt (was fetched but never used)
- [x] Model switched to `nvidia/nemotron-3-super-120b-a12b:free` (primary) + `nvidia/nemotron-3-nano-30b-a3b:free` (fallback) — free tier, tested 8/8 sections
- [x] Retry loop with API-error-string guard (`grep "API call failed"`) so rate-limit responses never send
- [x] Minimum 200-char length check before Telegram send
- [x] Vera alert via `send_telegram.sh` if both models fail

### career_market_search.sh (Priya)
- [x] Switched to `anthropic/claude-haiku-4-5` for web-toolset calls (faster, avoids free-tier timeouts)
- [x] 3-attempt retry loop with 30s between attempts
- [x] Writes to `${DATED_OUTPUT}.tmp` first; `mv` to final only on success + 200-char validation — Vera's stale-file check now works correctly when Priya fails
- [x] Telegram alert via `send_telegram.sh` if all retries fail

### jordan_market_review.sh (Jordan)
- [x] Switched to `anthropic/claude-haiku-4-5`; timeout raised 180s → 300s
- [x] 2-attempt retry with 20s between attempts
- [x] Relaxed Priya freshness check: 2h → 24h (Jordan always runs even on stale data)
- [x] Telegram alert on total failure

### Vera orchestrator
- [x] `send_telegram.sh` created at `system/scripts/` — shared alert sender for all agents
- [x] `orchestrator.py`: added `telegram_alert` action type to `act()`
- [x] `orchestrator.py`: `trigger_script` now non-blocking (`Popen`) — no longer blocks Vera for 600s
- [x] `orchestrator.py`: `log_failure` trigger supports `agent_filter` for per-agent failure detection
- [x] `rules.yaml`: added `career_priya_failed_alert` (priority 2) and `career_jordan_failed_alert` (priority 3) — Vera sends Telegram alert after 2 consecutive failures, 120-min throttle
- [x] `rules.yaml`: priorities renumbered (11 rules total)

### Crontab rearranged
- [x] `ingest_vectors`: 2:00 AM → **9:00 PM** — indexes day's work before pipeline check
- [x] `sync_workspace`: 2:00 AM → **9:30 PM** — after ingest; resolves 2 AM resource conflict
- [x] `pipeline_status`: 11:00 PM → **10:00 PM** — after ingest + sync; no more false alarms on ingest_vectors
- [x] `social_post_pipeline`: 5:30 AM → **4:00 AM** — 2-hour buffer before daily_brief
- [x] Duplicate `TZ=America/Edmonton` line removed; crontab grouped with section comments

---

## Still Open

### Hermes cron jobs (separate system)
- [x] `10c5ba59f709` — finance file watch — added 300s minimum-interval guard; script already gates on new-file detection so Hermes was not calling every minute
- [x] `640c837424fa` — hourly trading — `python3 run_hourly.py` — `.env` permissions fixed (now hermes:hermes 644); verify job runs next scheduled tick

### Permission fixes
- [x] `chown hermes:hermes /opt/data/.env && chmod 644 /opt/data/.env`
- [x] `chown hermes:hermes /opt/data/cron/jobs.json && chmod 644 /opt/data/cron/jobs.json`
- [x] `chown -R hermes:hermes /opt/data/agentic-os-root/system/logs/`

### Ghost cron entry
- [x] Already removed during crontab rearrangement; `morning_briefing.py` file is gone, no cron entry references it

### system_health_report.sh (reviewed 2026-06-27)
- [x] Removed redundant Hermes block — report_body sent directly to Telegram (eliminates paid model call + 180s timeout)
- [x] Atomic write for OUT_FILE (`tmp → mv`)
- [x] `.env` parser skips comment lines (false-positive key detection fixed)
- [x] Telegram token validated against `^[0-9]+:[A-Za-z0-9_-]{30,}$` format regex
- [x] Disk metric consolidated — removed conflicting inline `%` classification, `classify_disk()` (free MB) is sole signal
- [x] `os.popen()` replaced with `subprocess.run`
- [x] Schedule comment updated; added to crontab at `30 22 * * *` (10:30 PM, after pipeline_status)
- [x] `parse_mode: HTML` removed from Telegram payload

### Close the LEARNINGS loop
- [x] Add `learnings_implementation` workflow to `vera_workflows.py` — scans all LEARNINGS.md files for entries at promotion threshold (3 confirmed instances, or single-instance bypass), calls Hermes to propose the SOUL.md or parameter change, writes proposed diff to `data/vera/proposed_changes_YYYY-MM-DD.md` for human review, surfaces in Telegram brief
- [x] Add corresponding rule to `rules.yaml` — trigger: `state_age` on `last_learnings_review`, max_age_hours: 168 (weekly, same cadence as synthesis)
- [x] Vera constraint: proposed changes only — no auto-write to SOUL.md or script files; human approval required before implementation

### Health report findings (from Vera 2026-06-24)
- [x] **Marcus**: JOHN DOE replaced in 11 production files; `resume_instrumentation_tech_20260627.txt` created — 183 lines, ATS-safe, 14 instrumentation keywords, 23kV differentiator — reviewed and polished by sonnet 2026-06-27
- [x] **Observability**: Heartbeats added to `daily_brief.sh`, `amazon_storefront.sh`, `run_cycle.sh` — `.last_success` timestamp + LEARNINGS.md append on each successful run
- [ ] **Career sprint**: 5 applications before July 6 Crimson Group decision — use PTW 23kV solar differentiator

### Trading — paper strategy builds (2 cleared from scout 2026-06-28)
- [ ] **futures_roll_yield** (ETF proxy): build paper version on Alpaca — signal: compute roll yield from EIA API or Yahoo Finance futures tickers (CL=F); enter short USO when annualized contango >5%; exit on inversion or stop; backtest with statsmodels/pandas; est. 4–6 days; briefs at `trading/strategies/pipeline/futures_roll_yield/brief.md`
- [ ] **crypto_funding_rate** (delta-neutral): open Bybit testnet account; build funding rate monitor (Bybit `/v5/market/funding/history`); paper long spot + short perp BTC/ETH; exit trigger when funding turns negative (rolling 3-period avg); monitor margin buffer; est. 7–10 days; briefs at `trading/strategies/pipeline/crypto_funding_rate/brief.md`
- [ ] **OpenAlice/UTA integration**: revisit after both strategies are running on paper — UTA multi-venue abstraction earns its weight once Alpaca + Bybit testnet are live simultaneously
- [ ] **Trading — no trades executing**: prediction market strategy is running every 5 min during market hours but placing 0 orders; diagnose `execution.py` → `simulate_fill` path, check `ArbOpportunity` thresholds, verify Kalshi/Polymarket API credentials, review `trading.log` for silent failures — dedicated session

### Storefront — bootstrap
- [ ] **Amazon storefront bootstrap**: `amazon_storefront.sh` cron is wired (Sundays 8 AM) but `data/amazon_storefront/latest_opportunity.md` has never been seeded; run bootstrap pass manually, verify Scout can query Amazon product data, confirm `storefront.scout` agent entry in manifest matches script output path — dedicated session

