# Code Audit — SUGGESTIONS.md
**Audit Date:** 2026-06-30
**Agent:** Cass (code_audit.cass)
**Files Audited:** 5

---

**Overall Status: CRITICAL — Trading execution uses raw float arithmetic for financial calculations, fuzzy matching lacks deterministic tie-breaking, and multiple agent-call paths swallow errors without actionable context.**

---

## 1. projects/trading/run_cycle.sh

**Summary:** Wrapper script functional but brittle — hardcoded paths, no health checks, log rotation truncates instead of rotates, and success marker writes to two different LEARNINGS.md files creating drift.

### Critical Findings (Blockers)

| # | Issue | Before | After |
|---|-------|--------|-------|
| 1 | **Log truncation loses forensic history** — `truncate -s 0` destroys evidence needed for post-mortem | `truncate -s 0 "${LOG_FILE}"` | `mv "${LOG_FILE}" "${LOG_FILE}.$(date +%s)" && touch "${LOG_FILE}"` |
| 2 | **Dual LEARNINGS.md writes create drift** — writes to both `/opt/data/agentic-os-root/data/trading/.last_success` AND `/opt/data/projects/trading/LEARNINGS.md` | Two separate append operations | Single source of truth: write to one canonical location, symlink if needed |
| 3 | **No strategy health validation** — script assumes `--once` succeeds; no check that orders actually placed or positions reconciled | `"${PYTHON}" "${STRATEGY}" --once` | Capture exit code + parse strategy output for `orders_placed:` metric; alert if 0 for N consecutive cycles |
| 4 | **Hardcoded Python path** — prefers Hermes venv but no version check; statsmodels import may fail silently | `PYTHON="/opt/hermes/.venv/bin/python3"` | `PYTHON="$(command -v python3)"` + `python3 -c "import statsmodels" 2>/dev/null || PYTHON=/fallback` |

### Optimization Recommendations
- Add `set -o pipefail` (already have `set -euo pipefail` — good)
- Rotate logs with timestamped archives, keep last 7 days
- Emit structured JSON log lines for agent ingestion (timestamp, cycle_id, orders, pnl, latency_ms)

### Actionable Tasks
- [Task] Replace log truncation with rotation + retention policy
- [Task] Consolidate LEARNINGS.md to single canonical path
- [Task] Add strategy output parsing: require `orders_placed > 0` or `reason: "no_signal"` in JSON stdout
- [Task] Add Python dependency verification before strategy invocation

---

## 2. projects/trading/strategies/prediction_market/execution.py

**Summary:** Paper executor has **critical financial arithmetic bugs** — raw float for position sizing, P&L, and slippage; `simulate_fill` references undefined `opp.market_pair` and `market.yes_ask` attributes; `mark_to_market` assumes `yes_bid/yes_ask/no_bid/no_ask` on `MarketSnapshot` but model only defines `bid/ask`.

### Critical Findings (Blockers)

| # | Issue | Before | After |
|---|-------|--------|-------|
| 1 | **Float arithmetic on financial values** — `slippage_bps / 10000.0`, `price * (1 - slippage)`, `(price - entry_price) * quantity` all use `float` | `self.slippage = config.get("execution", {}).get("slippage_bps", 10) / 10_000.0` | `from decimal import Decimal, ROUND_HALF_UP`<br>`self.slippage = (Decimal(str(config.get("execution", {}).get("slippage_bps", 10))) / Decimal("10000")).quantize(Decimal("0.0001"))` |
| 2 | **`simulate_fill` accesses non-existent attributes** — `opp.market_pair[0]`, `market.yes_ask`, `market.yes_bid`, `market.question` — `ArbOpportunity` has `market_a_id`, `market_b_id`, `venue_a`, `venue_b`, `implied_spread_bps`, `size_usd`, `direction` | `market = opp.market_pair[0]`<br>`price = market.yes_ask` | Requires `MarketSnapshot` objects passed in or fetched. `ArbOpportunity` must carry snapshots or IDs to resolve them. |
| 3 | **`mark_to_market` assumes `yes_bid/yes_ask/no_bid/no_ask` on `MarketSnapshot`** — model only has `bid`, `ask` | `price = (snap.yes_bid + snap.yes_ask) / 2` | `price = (snap.bid + snap.ask) / 2` — or extend `MarketSnapshot` with side-specific fields |
| 4 | **`Fill.model_dump_json()`** — `NamedTuple` has no `model_dump_json()`; this will raise `AttributeError` at runtime | `f.write(fill.model_dump_json() + "\n")` | `import json`<br>`f.write(json.dumps(fill._asdict(), default=str) + "\n")` |
| 5 | **No input validation on `execute_opportunity`** — `opp.max_size <= 0` check but `max_size` not in `ArbOpportunity` dataclass | `if opp.max_size <= 0:` | `ArbOpportunity` needs `max_size: float` field; validate `> 0` and `< max_position_usd` |

### Optimization Recommendations
- All monetary values as `Decimal` with explicit quantization (4 decimal places for prices, 2 for USD)
- Add `__post_init__` validation to dataclasses
- `persist_fills` should use atomic write (temp file + rename)

### Actionable Tasks
- [Task] Migrate all financial arithmetic to `Decimal` with quantization
- [Task] Fix `ArbOpportunity` dataclass: add `max_size`, `market_a_snapshot`, `market_b_snapshot` (or IDs + resolver)
- [Task] Fix `MarketSnapshot` model or `mark_to_market` to use consistent field names
- [Task] Replace `Fill.model_dump_json()` with `json.dumps(fill._asdict(), default=str)`
- [Task] Add `__post_init__` validation: `quantity > 0`, `0 < price < 1`, `entry_price > 0`

---

## 3. projects/trading/strategies/prediction_market/discrepancy.py

**Summary:** Fuzzy matching logic truncated but visible issues: no deterministic tie-breaking when multiple Kalshi markets score equally, `min_similarity` as float threshold without calibration, and `rapidfuzz` token sort ratio can match semantically unrelated questions.

### Critical Findings (Blockers)

| # | Issue | Before | After |
|---|-------|--------|-------|
| 1 | **Non-deterministic match selection** — loop picks first `best_score` but dict iteration order is arbitrary (Python 3.7+ preserves insertion order, but `kalshi_index` built from list comprehension) | `for k_norm, k_snap in kalshi_index.items():` | Sort candidates by `(-score, k_norm)` then take first |
| 2 | **No semantic validation** — "Will Trump win 2024?" vs "Will Trump lose 2024?" can score high on token sort | `score = fuzz.token_sort_ratio(norm, k_norm)` | Add negation detection: `if "not " in norm or "lose" in norm:` invert logic or require manual review |
| 3 | **Threshold uncalibrated** — `0.8` arbitrary; no precision/recall data | `min_similarity: float = 0.8` | Make configurable via config; log match scores for audit |

### Optimization Recommendations
- Pre-filter by category/ticker/expiry before fuzzy match
- Cache normalized questions
- Emit match score in `ArbOpportunity` for downstream filtering

### Actionable Tasks
- [Task] Add deterministic tie-breaking: `sorted(candidates, key=lambda x: (-x[1], x[0].question))[0]`
- [Task] Add negation/antonym detection in `normalize_question` or post-match filter
- [Task] Make `min_similarity` config-driven with default 0.85
- [Task] Log all match scores (poly_q, kalshi_q, score) to JSONL for calibration

---

## 4. agentic-os-root/system/scripts/vera_workflows.py

**Summary:** Workflow orchestration has **error-swallowing patterns** that leave agents blind: `call_hermes` raises generic `RuntimeError` without stderr context, `learnings_routing` catches `Exception` and returns string instead of re-raising, `_load_manifest` returns `{}` on parse failure silently.

### Critical Findings (Blockers)

| # | Issue | Before | After |
|---|-------|--------|-------|
| 1 | **Generic exception swallowing** — `except Exception as e:` in `learnings_routing` loses stack trace and context | `except Exception as e:`<br>`log.error(...)`<br>`return f"failed: {e}"` | `except (json.JSONDecodeError, RuntimeError) as e:`<br>`log.exception(...)`<br>`raise` |
| 2 | **`call_hermes` truncates stderr to 200 chars** — hides root cause (OOM, auth, timeout) | `result.stderr[:200]` | `result.stderr[:2000]` or full stderr in exception |
| 3 | **`_load_manifest` returns `{}` on JSON decode error** — downstream code assumes keys exist, fails silently later | `except Exception:`<br>`return {}` | `except json.JSONDecodeError as e:`<br>`log.error(f"Manifest corrupt: {e}")`<br>`raise` |
| 4 | **`MANIFEST_AGENT_LEARNINGS` built at import time** — stale if manifest changes; no reload mechanism | `_MANIFEST: dict = _load_manifest()`<br>`MANIFEST_AGENT_LEARNINGS = _build_learnings_map()` | Function `get_learnings_map()` that reads manifest on demand, or add `reload_manifest()` |
| 5 | **`_append_to_md` not atomic under concurrent writes** — two workflows can interleave | `tmp.write_text(...)`<br>`os.replace(tmp, p)` | Good pattern but needs file lock (`fcntl` or `portalocker`) for multi-process safety |

### Optimization Recommendations
- `call_hermes`: return structured result `{stdout, stderr, exit_code, duration_ms}` instead of raising on non-zero
- `learnings_routing`: emit structured JSON to stdout for Vera state machine, not plain text
- Add type hints to all public functions (missing on `learnings_routing`, `failure_diagnosis`)

### Actionable Tasks
- [Task] Replace bare `except Exception` with specific exception types + `log.exception` + re-raise
- [Task] Increase stderr capture in `call_hermes` to 2000 chars; include in exception message
- [Task] Make `_load_manifest` raise on corrupt JSON; add `reload_manifest()` for runtime updates
- [Task] Add file locking to `_append_to_md` using `fcntl.flock`
- [Task] Add type hints to all workflow functions per project convention

---

## 5. projects/scripts/social_post_pipeline.sh

**Summary:** Pipeline functional but **fragile** — heredoc Python blocks embed secrets in process table, `timeout` kills without cleanup, reviewer prompt constructs 5 souls + draft in single call (token bloat), no validation of review output format before parsing.

### Critical Findings (Blockers)

| # | Issue | Before | After |
|---|-------|--------|-------|
| 1 | **Heredoc Python exposes env vars in `ps aux`** — `SOUL_PATH`, `DRAFTS_DIR`, `TODAY` visible to all users | `ALEX_PROMPT=$(DRAFTS_DIR=... python3 - <<'PYEOF'` | Write prompt to temp file with `chmod 600`, pass file path to Python |
| 2 | **Single batched reviewer call** — 5 souls + draft + style rules = ~15k tokens; failure loses all reviews | `ALL_REVIEWS=$(timeout 300 "$HERMES_BIN" -z "$COMBINED_REVIEWER_PROMPT")` | Loop 5 separate calls; each reviewer gets only their soul + draft (~3k tokens each) |
| 3 | **No output format validation** — parser assumes exact delimiter format; any deviation silently corrupts `latest_queued_post.md` | `echo "$ALL_REVIEWS" | awk ...` | Validate each review block matches regex before synthesis; fail fast with raw output logged |
| 4 | **`timeout` sends SIGTERM then SIGKILL** — Hermes may leave partial JSON in stdout; no retry | `timeout 300 "$HERMES_BIN" ...` | Wrap in retry loop (max 2) with exponential backoff; capture partial output |

### Optimization Recommendations
- Move reviewer souls to files, reference by path in prompt (reduces token cost)
- Cache Alex selection for 24h if draft pool unchanged
- Emit structured JSON from each reviewer instead of delimited text

### Actionable Tasks
- [Task] Replace heredoc env vars with temp file (`mktemp`, `chmod 600`, trap cleanup)
- [Task] Split batched reviewer call into 5 independent calls with per-reviewer timeout
- [Task] Add review output validator: regex for `VERDICT: (APPROVE|REVISE)`, `EDITS:`, `RATIONALE:`
- [Task] Add retry wrapper for Hermes calls (max 2, backoff 5s/15s)

---

## Cross-Cutting Actionable Tasks (Priority Order)

1. **[Task][CRITICAL] projects/trading/strategies/prediction_market/execution.py** — Migrate all financial arithmetic to `Decimal`; fix `ArbOpportunity`/`MarketSnapshot` field mismatches; fix `Fill` serialization
2. **[Task][CRITICAL] projects/trading/strategies/prediction_market/discrepancy.py** — Add deterministic tie-breaking; add negation detection; make threshold config-driven
3. **[Task][HIGH] projects/trading/run_cycle.sh** — Log rotation + single LEARNINGS.md + strategy output validation
4. **[Task][HIGH] agentic-os-root/system/scripts/vera_workflows.py** — Specific exception handling + stderr capture + manifest reload + file locking
5. **[Task][MEDIUM] projects/scripts/social_post_pipeline.sh** — Temp file for prompts, split reviewer calls, output validation, retry wrapper
