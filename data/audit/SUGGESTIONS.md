# Code Audit — SUGGESTIONS.md
**Audit Date:** 2026-07-07
**Agent:** Cass (code_audit.cass)
**Files Audited:** 5

---

# Code Audit — SUGGESTIONS.md
**Audit Date:** 2026-07-07
**Agent:** Cass (code_audit.cass)
**Files Audited:** 5

---

## Overall Status: CRITICAL - Multiple blocking issues found in trading and system scripts that could lead to financial loss, incorrect trading decisions, or system failure.

### FILE: agentic-os-root/workspace/trading/strategies/prediction_market/discrepancy.py
**Summary:** Implements arbitrage discrepancy detection between Polymarket and Kalshi, including market matching, spread calculation, and Kelly criterion-based position sizing.

**Critical Findings (Blockers):**
1. **Incorrect Kelly Formula in `kelly_size` function:** The function uses `kelly = edge / odds` where `edge` is the spread in decimal form and `odds` is set to `1.0 - buy_snap.yes_ask`. This is not the standard Kelly criterion formula and may produce incorrect bet sizing, leading to potential financial losses. The function lacks input validation (e.g., ensuring `bankroll > 0`, `fractional` in [0,1]) and does not ensure the Kelly fraction is bounded (though it caps the bet at the bankroll).
   - Before:
     ```python
     def kelly_size(
         edge: float,
         odds: float,
         bankroll: float,
         fractional: float = 0.25,
     ) -> float:
         """Fractional Kelly position sizing.

         ``edge`` and ``odds`` are expressed as decimals (e.g., 0.05 for 5%).
         """
         if odds <= 0:
             return 0.0
         kelly = edge / odds
         return max(0.0, min(bankroll, fractional * kelly * bankroll))
     ```
   - After: Requires review by a quantitative finance expert to correct the formula and add proper input validation. The function should implement the standard Kelly fraction: `f* = (bp - q) / b` for decimal odds `b`, probability `p`, and `q = 1-p`, or equivalent formulation for the given domain.

2. **Silent Error Handling in `match_markets` function:** The `try/except` block that writes to the match log file catches `OSError` and does nothing (`pass`), swallowing context and preventing any corrective action. This violates the self-healing error principle.
   - Before:
     ```python
     try:
         Path(_MATCH_LOG).parent.mkdir(parents=True, exist_ok=True)
         with open(_MATCH_LOG, "a") as _f:
             for entry in log_entries:
                 _f.write(json.dumps(entry) + "\n")
     except OSError:
         pass
     ```
   - After: Log the error and consider retrying or alerting:
     ```python
     try:
         Path(_MATCH_LOG).parent.mkdir(parents=True, exist_ok=True)
         with open(_MATCH_LOG, "a") as _f:
             for entry in log_entries:
                 _f.write(json.dumps(entry) + "\n")
     except OSError as e:
         _log.error(f"Failed to write match log: {e}")
         # Consider implementing a retry mechanism or alerting here
     ```

**Optimization Recommendations:**
- **Logging Inefficiency:** The `match_markets` function opens and closes the log file for each poly market, which is inefficient. Consider using Python's logging module with a file handler or batching writes.
- **Unnecessary Computation:** The function calculates similarities for all kalshi markets for each poly market, even when many scores are below 0.5. Consider pre-filtering or using approximate nearest neighbor search for large datasets.

**Actionable Tasks:**
- [Task] Review and correct the Kelly formula in `kelly_size` function with input validation.
- [Task] Replace silent `OSError` handling in `match_markets` with proper logging and error recovery.
- [Task] Optimize logging in `match_markets` to reduce file I/O overhead.
- [Task] Consider optimizing market matching algorithm for large datasets.

### FILE: agentic-os-root/workspace/trading/intel/news_sentiment.py
**Summary:** Processes OpenAlice news JSONL to generate sentiment scores per ticker using a financial keyword lexicon, outputting `sentiment_state.json` for strategy consumption.

**Critical Findings (Blockers):**
1. **Case-Sensitive Bare Ticker Matching:** The `_extract_tickers` function uses case-sensitive regex for bare ticker matching (e.g., `r'\b' + re.escape(ticker) + r'\b'`). This fails to match lowercase ticker mentions (e.g., 'jpm' for 'JPM'), causing false negatives. Additionally, single-letter tickers like 'C' produce false positives (e.g., matching 'Company').
   - Before:
     ```python
     # Bare ticker: word-boundary, case-sensitive (avoid 'ms' in 'customers')
     if re.search(r'\b' + re.escape(ticker) + r'\b', text):
         found.add(ticker)
         continue
     ```
   - After: Make bare ticker check case-insensitive and consider excluding single-letter tickers from bare matching (relying solely on aliases for them):
     ```python
     # Bare ticker: word-boundary, case-insensitive
     if re.search(r'\b' + re.escape(ticker) + r'\b', text, re.IGNORECASE):
         found.add(ticker)
         continue
     ```
     Additionally, for single-letter tickers, skip bare matching and rely exclusively on aliases to avoid false positives.

2. **Silent Exception Handling in `_active_tickers`:** The `try/except` blocks when reading `portfolio_state.json` and `discovered_pairs.json` catch all exceptions and do nothing (`pass`), hiding potential configuration or file issues.
   - Before:
     ```python
     try:
         pf = os.path.join(TRADING_ROOT, 'portfolio_state.json')
         if os.path.exists(pf):
             with open(pf) as f:
                 positions = json.load(f)
         tickers.update(sym for sym, qty in positions.items() if qty != 0)
     except Exception:
         pass
     ```
   - After: Log exceptions and consider falling back to safe defaults:
     ```python
     try:
         pf = os.path.join(TRADING_ROOT, 'portfolio_state.json')
         if os.path.exists(pf):
             with open(pf) as f:
                 positions = json.load(f)
         tickers.update(sym for sym, qty in positions.items() if qty != 0)
     except Exception as e:
         _log.warning(f"Failed to read portfolio_state.json: {e}")
     ```

**Optimization Recommendations:**
- **Inefficient Ticker Extraction:** The `_extract_tickets` function iterates over all tickers and aliases for every text, resulting in O(n*m) complexity. Consider building a combined regex pattern or trie for O(n) lookup.
- **Redundant Lowercasing:** The function converts text to lowercase for alias checks but not for bare ticker checks (after fix). Consider standardizing case once.

**Actionable Tasks:**
- [Task] Fix bare ticker matching in `_extract_tickers` to be case-insensitive and handle single-letter tickers safely.
- [Task] Replace silent exception handling in `_active_tickers` with proper logging.
- [Task] Optimize ticker extraction using regex compilation or trie for large watchlists.
- [Task] Consider adding unit tests for ticker extraction edge cases.

### FILE: agentic-os-root/system/scripts/orchestrator.py
**Summary:** Vera — Agentic OS Orchestrator implementing a sense→decide→act loop to manage agent execution based on rules and system state.

**Critical Findings (Blockers):**
1. **Undefined Function Call:** The `act` function is invoked in the main block (`act(actions, state, os_root)`) but is never defined or imported in this file, causing a `NameError` when the script is executed.
   - Evidence: Line 540: `act(actions, state, os_root)` — no definition of `act` in the file.
   - After: Either define the `act` function in this file or import it from the correct module.

2. **Unhandled JSON Decode Error in `sense` Function:** The `manifest.json` file is read without catching `json.JSONDecodeError`. If the file contains invalid JSON, the orchestrator will crash with an unhandled exception.
   - Before:
     ```python
     manifest_path = Path(os_root) / "system" / "manifest.json"
     manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
     ```
   - After: Wrap the JSON parsing in a try/except block:
     ```python
     manifest_path = Path(os_root) / "system" / "manifest.json"
     if manifest_path.exists():
         try:
             manifest = json.loads(manifest_path.read_text())
         except json.JSONDecodeError as e:
             log.error(f"[vera] Failed to parse manifest.json: {e}; proceeding with empty manifest")
             manifest = {}
     else:
         manifest = {}
     ```

**Optimization Recommendations:**
- **Complex Failure Parsing:** The `_parse_consecutive_failures` function uses complex logic to parse log files. Consider simplifying by having agents write a simple status file or using structured logging.
- **Rule Evaluation Efficiency:** The `decide` function evaluates all rules sequentially. For large rule sets, consider indexing rules by trigger type for faster lookup.

**Actionable Tasks:**
- [Task] Define or import the missing `act` function to resolve the `NameError`.
- [Task] Add `JSONDecodeError` handling when reading `manifest.json` in the `sense` function.
- [Task] Refactor `_parse_consecutive_failures` for simplicity and robustness.
- [Task] Consider indexing rules by trigger type to optimize `decide` performance.

### FILE: agentic-os-root/workspace/scripts/code_audit.sh
**Summary:** Biweekly script that collects target files and invokes Hermes to generate an agentic code audit report.

**Critical Findings (Blockers):**
- None identified. The script follows defensive practices (`set -euo pipefail`, temporary directory cleanup, existence checks for directories).

**Optimization Recommendations:**
- **Explicit File Existence Checks:** While `set -e` catches missing files, adding explicit checks for critical files (e.g., `SOUL_FILE`) with user-friendly error messages would improve usability.
- **Logging Enhancement:** Consider logging the number of files collected per target directory for debugging.

**Actionable Tasks:**
- [Task] Add explicit existence checks for `SOUL_FILE` and `MEMORY_FILE` with informative error messages.
- [Task] Log file counts per target during collection for better observability.

### FILE: agentic-os-root/workspace/scripts/social_post_pipeline.sh
**Summary:** Every-other-day LinkedIn post consensus pipeline: draft selection → 5-agent review → synthesis → publishing.

**Critical Findings (Blockers):**
1. **Missing Directory Creation for Output Files:** The script writes to `OUTPUT_FILE` and `PIPELINE_STATE` without ensuring their parent directory (`$RS_ROOT/marketing/social_media/`) exists, risking failure if the directory is absent.
   - Before: No `mkdir -p` for the output directory.
   - After: Add directory creation:
     ```bash
     mkdir -p "$RS_ROOT/marketing/social_media"
     ```

**Optimization Recommendations:**
- **Modularity:** Break the monolithic script into smaller, reusable functions (e.g., for reviewer calls, synthesis) to improve readability and maintainability.
- **Configuration Centralization:** Move hardcoded paths and variables to a configuration file or environment-specific defaults.

**Actionable Tasks:**
- [Task] Add `mkdir -p "$RS_ROOT/marketing/social_media"` before writing `OUTPUT_FILE` and `PIPELINE_STATE`.
- [Task] Refactor the script into modular functions for better maintainability.
- [Task] Consider externalizing configuration (paths, reviewer souls) to a config file.

--- 
**END OF AUDIT REPORT**
