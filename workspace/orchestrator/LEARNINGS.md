
## [Vera — 2026-07-22 | Source: code_audit.cass]
- Undefined act() function called in orchestrator.py main block causes NameError preventing execution.
- Unhandled JSONDecodeError when reading manifest.json crashes orchestrator on invalid JSON.
- Complex _parse_consecutive_failures logic is fragile; structured status files would simplify failure tracking.

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Orchestrator log parsing uses brittle string matching poisoning consecutive_failures with stale errors
- Reads all agent log files on every pass causing O(N) filesystem latency

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Log parsing for agent health uses brittle string matching that misclassifies stale [ERROR] lines as current failures
- consecutive_failures count poisoned by [ERROR] substrings appearing in successful run logs
- Reads all agent log files on every orchestrator pass without mtime-based caching

## [Vera — 2026-08-05 | Source: code_audit.cass]
- Orchestrator log parsing uses brittle string matching that can be poisoned by stale errors from days ago
- Reads all agent log files on every pass causing O(N) filesystem latency
- preflight.sh lacks check for trading .env and Alpaca credentials and uses non-portable GNU df syntax
