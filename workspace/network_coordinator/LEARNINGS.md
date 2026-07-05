# Ren (network_coordinator) — Learnings Log

*Agent: Network Coordinator | Initialized: 2026-06-29*

---

### LEARN-R-001 | 2026-06-28 | ORIGIN
**What happened:** OpenRouter monthly budget cap was hit on 2026-06-28. All Hermes calls began returning 403 "Budget limit exceeded." No agent had visibility into this — each called Hermes independently, unaware others were also failing. The result: 240+ redundant failed API calls, a 14-hour blind spot, and a Vera cascade that exhausted retries against an already-dead budget.
**Root cause:** No coordination layer between agents sharing an API budget. Each agent treated the API as an independent resource.
**Response:** Ren was created as the central relay: rate-limiting, exponential backoff, MTU fragmentation, and budget error flagging. `_flag_budget_error()` touches `data/vera/budget_alert_flag` on any 403/budget/limit-exceeded exception, triggering a Vera Telegram alert within 10 minutes.
**Pending:** `_execute()` method is a stub until OpenRouter budget resets 2026-07-01. Requires `API_KEY` and `BASE_URL` env vars.
**Status:** Integrated (partial — pending live wiring)

### LEARN-R-002 | 2026-06-29 | FLAGGING
**What happened:** The `:online` suffix on `openai/gpt-oss-20b:free:online` was evaluated as a candidate model for web-search scripts. It was rejected because it creates two competing web data sources: OpenRouter's API-level grounding AND Hermes' `-t web` toolset. The model may satisfy web queries from its own context without ever calling the Hermes tool, producing inconsistent output in structured pipelines.
**Root cause:** `:online` grounding and tool-use web search are incompatible patterns in the same call.
**Rule:** Never use `:online` models on scripts that also pass `-t web` to Hermes. Choose one web data source per pipeline step.
**Status:** Integrated
