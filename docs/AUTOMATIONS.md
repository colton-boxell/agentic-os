# Agentic OS — Automation Workflows

**Regenerated:** 2026-07-03 (post-hardening)  
**Timezone:** America/Edmonton — the **system clock** is set to Edmonton local time and all cron schedules are written in local time. Do not convert schedules to UTC; DST is handled by the OS. (Before 2026-07-03 the host ran UTC and every job fired 6 hours early.)  
**Source of truth:** `system/manifest.json` — every cron entry must have a matching `scheduler.jobs` record (with `script` field). The nightly drift checker (`system/scripts/check_scheduler_consistency.py`, run inside `pipeline_status.sh` at 22:00) alerts via Telegram if manifest, crontab, and disk ever disagree.

---

## Architecture

- **Vera** (`system.vera`) orchestrates: every 10 min 6 AM–2 PM, hourly otherwise (`0 0-5,15-23`). The two schedules are flock-guarded (`system/locks/vera.lock`) so passes never overlap; state writes use unique temp files + atomic rename.
- **Shared library** `system/scripts/lib/common.sh` provides `load_env`, `telegram_send`, `hermes_call_with_retry` (discards partial output from failed attempts — never write a failed model call to a data file), and `with_lock`. All new scripts must use it.
- **Inference:** Hermes routes through the loopback OmniRoute proxy (`os-standard` combo by default; `os-precision` for structured-output agents — scanner, rainmaker, secops). OmniRoute fails over across providers (OpenRouter → NVIDIA NIM → Cerebras) before surfacing a 429 alert. Toggle with `system/scripts/hermes_route.sh {omniroute|direct}`.
- All scheduled agents log to `system/logs/<job>.log`; `pipeline_status.sh` verifies success signals nightly.

## Scheduled jobs (21, all Edmonton local)

| Job | Schedule | Agent | Script | Workflow |
|---|---|---|---|---|
| `daily_brief` | 0 6 * * * | system.daily_brief | scripts/daily_brief.sh | Meal plan + training + Jordan's career brief + trading snapshot + Vera flags **+ Vera workflow proposals (<7 d old)** → Telegram |
| `compile_context` | 0 8 * * * | career.priya | career/scripts/compile_context.sh | Pre-compile static context for career agents |
| `career_market_search` | 0 10 * * * | career.priya | scripts/career_market_search.sh | Job-board search → validated `top_roles_*.md` (header + ≥500 chars required; fails loudly, never writes garbage) |
| `jordan_market_review` | 30 10 * * * | career.jordan | scripts/jordan_market_review.sh | Strategic review of Priya's output → `jordan_brief_*.md` (same validation contract) |
| `trading_cycle` | */5 7-13 * * 1-5 | trading.counsel | trading/run_cycle.sh | Stat-arb paper trading cycle (quant signals, risk limits, sentiment veto) |
| `trading_close` | 5 14 * * 1-5 | trading.counsel | scripts/trading_close.sh | EOD position handling + equity snapshot |
| `trading_scanner` | 0 6 * * 0 | trading.scanner | trading/scanner/scanner.py | Weekly cointegrated-pair discovery → `discovered_pairs.json` |
| `amazon_storefront` | 0 8 * * 0 | storefront.scout | scripts/amazon_storefront.sh | Weekly FBA opportunity pipeline |
| `generate_meal_plan` | 0 9 * * 6 | system.daily_brief | scripts/generate_meal_plan.sh | Next-ISO-week meal plan (alerts on failure) |
| `social_post_pipeline` | 0 4 */2 * * | research.alex | scripts/social_post_pipeline.sh | Alex selects draft → 5-agent review → queued post → Telegram (send failure now fatal) |
| `product_watchdog` | 0 */2 * * * | research.alex | scripts/product_watchdog.sh | New `*_APPROVED*` product → fresh 5-draft pool (core shared with generate_social_drafts via `lib/social_drafts_core.sh`) |
| `ui_watcher` | 0 8,11,14,17,20 * * 1-5 | petty_cash.scout | scripts/ui_watcher.sh | User Interviews study alerts → Telegram |
| `trading_weekly_report` | 0 18 * * 0 | trading.risk | scripts/trading_weekly_report.sh | **NEW** — weekly P&L, Sharpe (20+ day min), drawdown from EOD snapshots → Telegram; optional free-model narrative, numeric report sent regardless |
| `finance_weekly_snapshot` | 30 18 * * 0 | finance.pipeline | scripts/finance_weekly_snapshot.sh | **NEW** — net worth / cash / YTD income deltas from the two newest processed statements → Telegram |
| `ingest_vectors` | 0 21 * * * | system.vectors | system/scripts/ingest_vectors.py | Vector index refresh (flock-guarded) |
| `sync_workspace` | 30 21 * * * | system.sync | system/scripts/sync_workspace.py | Workspace/projects sync + project registration (flock-guarded) |
| `pipeline_status` | 0 22 * * * | system.health_report | scripts/pipeline_status.sh | Log-based success check of all jobs **+ scheduler drift check** → Telegram |
| `system_health_report` | 30 22 * * * | system.health_report | scripts/system_health_report.sh | Disk / vector freshness / API keys / trading health → Telegram |
| `code_audit` | 0 3 1,15 * * | code_audit.cass | scripts/code_audit.sh | Bi-monthly code audit → `data/audit/SUGGESTIONS.md` |
| `vera_active` | */10 6-14 * * * | system.vera | scripts/orchestrator.sh | Sense → decide → act orchestration pass |
| `vera_heartbeat` | 0 0-5,15-23 * * * | system.vera | scripts/orchestrator.sh | Off-hours pass (window excludes active hours — no overlap) |

## Vera cross-agent synthesis → workflow proposals

`cross_agent_synthesis` (daily, via `vera_workflows.py`) now returns `{findings, proposed_workflows}`:
- Findings → `data/vera/synthesis_YYYY-MM-DD.md` (as before)
- **Proposed new automations** (composable from existing agents, max 3) → `data/vera/proposals_YYYY-MM-DD.md`, with pointer `data/vera/.latest_proposals`
- `daily_brief.sh` surfaces proposals in the morning brief while they're under 7 days old. Proposals are suggestions only — human review before implementation.

## On-demand agents (no schedule)

career.jordan*/marcus/dana/sam, trading.quant/risk*/intel/strategies, finance.pipeline*, research.victoria/marcus/sophia/alex*/james/dana, research.synthesis, petty_cash.scout*, code_audit.cass*, system.network_coordinator (Ren) — invoked by Vera triggers, pipeline handoffs (Priya→Jordan, Scanner→Counsel), or user sessions. Asterisked agents also own a scheduled job above.

## Reliability contract (added 2026-07-03)

1. **Manifest is truth** — add any new cron job to `scheduler.jobs` (with `script`) and the agent's `automation` block, or the nightly drift alert fires.
2. **No partial-output writes** — model calls go through `hermes_call_with_retry`; output files are only written after content validation (expected header + minimum length) and via temp-file + rename.
3. **Single instance** — any script that both cron and Vera can start takes a `with_lock`/fcntl lock; second instance exits 0.
4. **Fail loudly** — every scheduled script exits non-zero on failure and sends one Telegram alert; `pipeline_status` catches anything silent.
5. **Secrets** — `/opt/data/.env` is `root:hermes 640`; never write tokens to predictable /tmp paths (use `mktemp`).
