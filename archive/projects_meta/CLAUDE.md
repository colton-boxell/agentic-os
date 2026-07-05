# CLAUDE.md — Colton Boxell's Project System

This file gives Claude Code the context needed to work effectively across all projects under `/opt/data/projects/`. Read it fully before touching any script, agent, or cron job.

---

## 1. Purpose & Revenue Thesis

This system is building toward **diversified digital income** operated from a single Linux host on free or near-free infrastructure. Every project either generates revenue, accumulates credentials that increase earning capacity, or reduces costs.

**Active revenue streams (in order of current maturity):**

| Stream | Project | Stage | Path to income |
|---|---|---|---|
| Career optimization | `career/` | Active — 4th-year apprentice | Higher wage via Red Seal Jan 2027 → instrumentation dual-ticket → $110k–$140k by 2029 |
| Research PDF sales | `research_synthesis/` | Live — $27 USD on Payhip | LinkedIn funnel → PDF sales → series catalogue |
| Statistical arbitrage | `trading/` | Paper trading — Alpaca | 6+ months positive Sharpe required before live capital |
| Education products | `education/` | Early — exam prep tools | Electrical exam bank; BJJ for MMA course in `martial_arts/` |
| Amazon FBA | `amazon_storefront/` | Early — pipeline built | Niche private label → $10k/month profit target |

**Governing constraint:** All inference routes through **Hermes on OpenRouter free tier**. No paid API keys may be added without explicit human approval. The system must stay operational at $0/month compute cost.

---

## 2. Directory Map

```
/opt/data/
├── projects/                    ← you are here (CLAUDE.md scope)
│   ├── scripts/                 ← all cron-executed automation scripts
│   ├── career/                  ← 5-agent career advisory board
│   ├── trading/                 ← stat-arb system (quant/scanner/intel/risk)
│   ├── research_synthesis/      ← AI+Society PDF pipeline & storefront
│   ├── accounting_and_forecast/ ← personal finance pipeline (TD Bank)
│   ├── grocery_planning/        ← weekly meal plan + PC Express price cache
│   ├── cuisine/                 ← recipe source files for meal planner
│   ├── martial_arts/            ← BJJ technique wiki + S&C calendar
│   ├── education/               ← exam prep tools (electrical 3rd/4th period)
│   ├── home_improvement/        ← reference only
│   └── amazon_storefront/       ← weekly FBA product discovery pipeline (storefront.scout)
│
├── agentic-os-root/             ← OS_ROOT; the orchestration layer
│   ├── system/
│   │   ├── manifest.json        ← agent registry (source of truth for all agents)
│   │   ├── policies/global.md   ← system-wide guardrails (read before adding agents)
│   │   ├── scripts/             ← preflight.sh, ingest_vectors.py
│   │   └── logs/                ← all cron job logs land here
│   ├── agents/                  ← per-agent YAML descriptors
│   ├── data/                    ← agent-written output (career/, trading/, research/)
│   ├── memory/
│   │   ├── vectors/index.db     ← SQLite FTS5 full-text search index
│   │   └── short-term/          ← session buffers for cross-agent handoffs
│   └── workspace/               ← sandboxed execution scratch space
│
├── config.yaml                  ← Hermes config (model, fallbacks, MCP servers)
└── .env                         ← API keys (OPENROUTER, TELEGRAM, FIRECRAWL, OS_ROOT)
```

**Key paths as variables** (all scripts must set these):
```bash
export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
```

---

## 3. Agent Architecture

Every domain follows the same pattern:

```
project/
├── SOUL.md      ← identity, purpose, operating principles, decision authority
├── MEMORY.md    ← current state: what the agent knows right now
└── LEARNINGS.md ← proposed rule updates (human-gated before SOUL.md integration)
```

**Registered agents** (canonical source: `agentic-os-root/system/manifest.json`):

| ID | Role | Project |
|---|---|---|
| `career.jordan` | Career Strategist | career/strategy/ |
| `career.priya` | Market Intelligence | career/market/ |
| `career.marcus` | Resume & Brand Coach | career/brand/ |
| `career.dana` | Credentials Advisor | career/credentials/ |
| `career.sam` | Compensation Coach | career/compensation/ |
| `trading.counsel` | Stat-Arb System | trading/ |
| `finance.pipeline` | Personal Finance | accounting_and_forecast/ |
| `research.synthesis` | AI+Society Pipeline | research_synthesis/ |
| `system.daily_brief` | Morning synthesis → Telegram | scripts/daily_brief.sh |

**Adding a new agent:** create SOUL/MEMORY/LEARNINGS.md in the project directory, add a YAML descriptor to `agentic-os-root/agents/`, and register in `manifest.json`. Run `ingest_vectors.py` to index the new SOUL.md.

**Policy hierarchy:** `policies/global.md` > agent SOUL.md > agent MEMORY.md. Global policies cannot be overridden by any agent.

---

## 4. Agentic OS & Cron Pipeline

**Cron schedule (TZ=America/Edmonton):**

| Time | Script | Agent | Output |
|---|---|---|---|
| 06:00 daily | `scripts/daily_brief.sh` | system.daily_brief | Telegram message |
| 10:00 daily | `scripts/career_market_search.sh` | career.priya | `data/career/top_roles_YYYY-MM-DD.md` |
| 10:30 daily | `scripts/jordan_market_review.sh` | career.jordan | `data/career/jordan_brief_YYYY-MM-DD.md` |
| 02:00 daily | `ingest_vectors.py` | system | SQLite FTS5 index rebuild |
| 09:00 Saturday | `scripts/generate_meal_plan.sh` | system | `grocery_planning/weekly/week_YYYY_WNN.md` |
| 08:00 Sunday   | `scripts/amazon_storefront.sh` | storefront.scout | `amazon_storefront/products/YYYY-WNN_<slug>/` |
| 14:05 Mon–Fri | `scripts/trading_close.sh` | trading.counsel | position close log |
| */5 07–13 Mon–Fri | `trading/run_cycle.sh` | trading.counsel | strategy.py cycle |

**Cron scripts must:**
1. Export `HERMES_HOME="/opt/data"` and set `OS_ROOT` — cron inherits no environment
2. Call `preflight.sh <job_id>` before any inference — it gates on vector freshness, disk space, and job-specific preconditions
3. Write logs to `agentic-os-root/system/logs/<job_name>.log`
4. Build prompts containing file content via Python subprocess, not bash heredocs — bash expands `$` in file contents causing `unbound variable` errors

**Multi-agent handoff pattern** (Priya → Jordan is the template):
- Agent A writes output to `agentic-os-root/data/<domain>/`
- Agent B reads that file and adds its own layer; writes `agentic-os-root/data/<domain>/`
- Session buffer written to `memory/short-term/` for audit trail
- Downstream consumer (daily brief) reads Agent B's output first, falls back to Agent A's

---

## 5. Inference & MCP

**Hermes CLI:**
```bash
HERMES_HOME=/opt/data /opt/hermes/.venv/bin/hermes -z "$PROMPT"          # oneshot
HERMES_HOME=/opt/data /opt/hermes/.venv/bin/hermes -t web -z "$PROMPT"   # with web search
```

**Model config** (`/opt/data/config.yaml`):
- Primary: `nvidia/nemotron-3-ultra-550b-a55b:free`
- Fallback chain key: `fallback_model` (list of dicts with `provider` + `model`) — NOT `fallback_providers`
- Fallback 1: `openai/gpt-oss-120b:free` | Fallback 2: `google/gemma-4-31b-it:free`

**MCP servers registered in hermes:**

| Name | Command | Purpose |
|---|---|---|
| `playwright` | `npx @playwright/mcp@latest --browser chromium --executable-path /usr/bin/chromium --headless` | Browser automation |
| `firecrawl` | `npx firecrawl-mcp` | Web scraping (API key in .env) |
| `agentic-os` | `agentic-os-root/system/mcp_server.py` | Agent registry, vector query, session buffers |

**Critical: hermes `-z` (oneshot) does NOT initialize MCP servers.** If a script needs an MCP tool (firecrawl, playwright), call the server directly via JSON-RPC over stdio subprocess — do not route through `hermes -z`. See `grocery_planning/scripts/pc_express.py::auto_fetch_prices()` for the working pattern.

**PC Express scraping:** use `rapid.pcexpress.ca` — `www.pcexpress.ca` blocks all automated access.

---

## 6. Revenue Stream Details

### Career (primary near-term income)
Colton is a **4th-year electrical apprentice** as of June 2026 (Period 3 complete, NAIT done). Red Seal target Jan 2027. The 5-agent advisory board runs daily market searches (Priya, 10 AM) and strategic reviews (Jordan, 10:30 AM). The daily brief surfaces the top pick each morning. No agent may submit applications — human approval required for every application.

Key differentiators: Engineering Physics BSc, QinetiQ GCS engineering (2014–2017), PTW Energy SCADA solar tracking, 23 kV medium voltage. Lead with SCADA + medium voltage for instrumentation roles.

### Research PDF Sales
Pipeline: Hermes-assisted literature synthesis → WeasyPrint PDF → Payhip storefront ($27 USD). LinkedIn is the sole distribution channel (text-only posts, 1×/week). AI disclosure mandatory in all products. No agent may post to LinkedIn autonomously — human reviews all drafts. Month 3 check-in: 2026-09-08.

### Statistical Arbitrage
Paper trading on Alpaca. Pairs discovered via cointegration scan (`scanner/scanner.py`). Strategy cycle every 5 min during market hours (`strategy.py`). Sentiment veto via OpenAlice. **No live capital until 6+ months positive Sharpe + explicit written human approval.** State files live in `agentic-os-root/data/trading/`.

### Education Products
`education/` contains electrical exam prep tools (3rd/4th period question bank generator). `martial_arts/Online Courses/` is the target directory for a BJJ for MMA course — content pipeline not yet built. Both are early-stage; don't over-invest without revenue signal from research PDFs first.

---

## 7. Hard Rules

**Human approval required before:**
- Any content published to LinkedIn, Payhip, or any external platform
- Any job application submitted on Colton's behalf
- Any migration from paper to live trading capital
- Adding any paid API dependency

**Never:**
- Add a cron script without exporting `HERMES_HOME` and setting `OS_ROOT`
- Use `timeout` command wrapping Python scripts in this environment — causes silent SIGKILL (exit 137)
- Call `hermes -z` and expect MCP tools to be available — they won't initialize
- Construct or guess URLs in job postings — use search page URL as fallback (URL integrity rule in Priya's SOUL.md)
- Write sensitive data (API keys, PII) to any file in the project directories — use `/opt/data/.env`
- Use `fallback_providers` as the hermes fallback config key — correct key is `fallback_model`

**Always:**
- Build prompts that read from files containing `$` characters using Python subprocess with env vars, not bash heredocs
- Write logs to `agentic-os-root/system/logs/` with `[agent_id] ACTION: outcome` format
- Run `preflight.sh` at the top of every cron-scheduled script
- Read a project's SOUL.md before modifying its agent scripts — operating principles override implementation convenience
- Check `manifest.json` before adding new agents or capabilities to ensure no boundary conflicts
- After any change to SOUL.md or MEMORY.md files, queue a run of `ingest_vectors.py` to keep the FTS5 index current

---

## TODO

- [ ] **Wire in ui-ux-pro-max plugin** — repo cloned to `/opt/data/home/.claude/plugins/marketplaces/ui-ux-pro-max-skill`, cache dir created at `/opt/data/home/.claude/plugins/cache/ui-ux-pro-max-skill/ui-ux-pro-max/2.6.2/`. Blocked on auto-mode classifier preventing writes to `.claude/` plugin cache. Needs: copy skill files into cache, then register in `installed_plugins.json` and `known_marketplaces.json`. Relevant for frontend work across research_synthesis, amazon_storefront, and education products.
