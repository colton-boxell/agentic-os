# Agentic OS — Transition Strategy

**Version:** 0.1.0  
**Owner:** Colton Boxell  
**Created:** 2026-06-23  
**Status:** Phase 1 complete, Phase 2 complete (2026-06-24), Phase 3 complete (2026-06-25)

---

## Current Stage — 2026-06-25

Phases 1, 2, and 3 are complete. The OS has full agent orchestration: `mcp_server.py` is live and registered with Hermes as the `agentic-os` MCP server (12 tools covering agent registry, memory search, data layer, session buffers, and system status). The FTS5 vector index is populated (55 chunks across agent_souls, agent_memory, career_postings) and maintained nightly at 02:00 MT. Vera's rule set covers cross-agent dependency scheduling, vector freshness, and weekly synthesis. Short-term session buffers are operational.

**Project goal:** agentic-os-root is a portable, self-contained environment — copying this directory to a live-boot USB provides full access to the agentic structure on any machine with computing power.

**Next:** Phase 4 (Intelligence Layer) — define below.

---

## Overview

The goal is to transform a scattered collection of independent projects into a unified
state-management and retrieval system — an agentic OS where agents share memory, data
flows through a single ingestion layer, and system behaviour is fully observable and
auditable from one location.

Migration is sequenced by risk: infrastructure and data copies first, live path updates
second, new capabilities (vectors, MCP) third. Nothing running in production is touched
until a safe replacement is in place.

---

## Phase 1 — Structure + Registry ✅ Complete (2026-06-23)

**Objective:** Build the skeleton and establish observability with zero breakage.

| Task | Status |
|---|---|
| Create `/agentic-os-root/` directory skeleton | ✅ |
| Write `system/manifest.json` — all 8 agents registered | ✅ |
| Write `system/policies/global.md` — 7 system guardrails | ✅ |
| Redirect all cron log outputs to `system/logs/` | ✅ |
| Copy career data to `data/career/`; update read/write paths in scripts | ✅ |
| Copy trading state snapshots to `data/trading/` | ✅ |
| Symlink all projects into `workspace/` | ✅ |
| Remove `/life/` ghost directory and 3 dead cron entries | ✅ |

---

## Phase 2 — Memory + Path Migration ✅ Complete (2026-06-24)

**Objective:** Route all live state writes through `data/`, stand up shared memory
infrastructure, and register agents with capability configs.

### 2a — Populate `agents/`
Register each agent with a standalone config file (capabilities, tools, MCP connections).
Separate from manifest.json (which is the registry index); these are the per-agent
operating specs.

**Agents to register:** jordan, priya, marcus, dana, sam, trading-counsel,
finance-pipeline, research-synthesis, system-daily-brief

### 2b — Trading path migration
Update `TRADING_ROOT` in `quant/strategy.py` and `scanner/scanner.py` to write state
files to `data/trading/`. These are the highest-frequency writers in the system
(every 5 min during market hours). Must be verified during non-market hours.

**Files affected:**
- `quant/strategy.py` → `discovered_pairs.json`, `pairs_state.json`, `portfolio_state.json`, `sentiment_state.json`
- `scanner/scanner.py` → `cointegrated_pairs.csv`, `discovered_pairs.json`

**Risk:** Medium. A bad path breaks live trading. Migrate during off-hours; verify by
reading state files at new location after first market-hours cycle.

### 2c — Vector store (`memory/vectors/`)
Stand up a ChromaDB instance for shared semantic search across all agent memory.

**Collections to build:**
- `agent_souls` — all SOUL.md files (agent identity + principles)
- `agent_memory` — all MEMORY.md files (accumulated knowledge)
- `career_postings` — top_roles_*.md files (job intelligence)
- `research` — research_synthesis outputs

**Tooling:** ChromaDB + local sentence-transformer embeddings (no API cost).
**Ingestion script:** `system/scripts/ingest_vectors.py` — runs on demand and nightly.

### 2d — Long-term memory compilation (`memory/long-term/`)
Compile distilled insights from each agent's MEMORY.md and LEARNINGS.md into
structured long-term memory documents. These are human-readable summaries that
any agent can load as context without reading the full project directory.

### 2e — Finance + grocery data
Copy accounting pipeline outputs and weekly meal plans into `data/finance/` and
`data/grocery/`. Update `accounting_and_forecast` pipeline to write reports to
`data/finance/processed/`.

---

## Phase 3 — Agent Orchestration ✅ Complete (2026-06-25)

**Objective:** Agents communicate through the OS rather than through ad-hoc file conventions.

| Task | Status | Notes |
|---|---|---|
| MCP server for manifest.json | ✅ | `system/mcp_server.py` — 12 tools, registered with Hermes as `agentic-os` |
| Short-term session buffers | ✅ | session_create/write/read/list tools live; `memory/short-term/` in use |
| Cross-agent memory reads | ✅ | `query_memory` FTS5 tool — 55 chunks indexed, nightly refresh at 02:00 MT |
| Scheduler aware of agent state | ✅ | Vera rules: `vectors_stale`, `career_priya_stale`, `career_jordan_ready` dependency chain |
| Hermes gateway as OS bus | ✅ | `agentic-os` registered in Hermes MCP server list |

---

## Phase 3b — Research Council Registration ✅ Complete (2026-06-25)

**Objective:** Decompose the monolithic `research.synthesis` entry into individually registered agents, matching the career project's multi-agent structure.

| Task | Status | Notes |
|---|---|---|
| Replace `research.synthesis` with 6 individual agents in manifest.json | ✅ | victoria, marcus, sophia, alex, james, dana — 17 total agents |
| Write per-agent YAML configs in `agents/` | ✅ | `research_victoria.yaml` … `research_dana.yaml` |
| Remove old `research_synthesis.yaml` and `agents/research/` | ✅ | |
| Re-run vector ingest | ✅ | 63 → 119 chunks; all 6 agents indexed with full attribution |
| Refactor `ingest_vectors.py` soul/memory ingestion to read from manifest | ✅ | New agent registrations now auto-picked up nightly — no hardcoded lists |

---

## Phase 4 — Intelligence Layer (Future)

**Objective:** Move from reactive rule-firing to proactive cross-domain reasoning — agents surface insights without being explicitly asked.

| Task | Notes |
|---|---|
| Semantic embeddings | Replace FTS5 keyword search with sentence-transformer vectors for concept-level memory retrieval |
| Research collection ingestion | Pipe `research_synthesis` outputs into `data/research/` + ingest into index |
| Cross-domain synthesis triggers | Vera rule: when trading sentiment shifts significantly, brief career.jordan on timeline pressure |
| Amazon storefront ↔ finance linkage | Route storefront revenue into `data/finance/` for unified cash-flow view |
| USB portability test | Full cold-start drill: copy agentic-os-root to USB, boot on clean machine, verify all agent scripts resolve |

---

## Migration Principles

1. **Copy before move.** Data is copied to the new location and scripts updated before
   old files are removed. Never delete source until destination is verified live.
2. **One project at a time.** Path migrations are done per-project, not bulk. Each
   migration is tested before the next begins.
3. **Cron jobs are the last thing touched.** Script paths are updated first; cron entries
   updated only after the script runs cleanly at the new path.
4. **Non-market-hours for trading.** Any change to trading scripts executes outside
   07:00–14:00 MDT Monday–Friday.
5. **Manifest stays current.** Every path change is reflected in manifest.json on the
   same commit/session.
