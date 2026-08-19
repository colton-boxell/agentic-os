# cto_new — Project Soul

> **Status: mothballed 2026-08-15 (gym niche pivot), cut from the org 2026-08-16 (org prune).** Per `PROJECT.yaml`, cto_new is not a stream under the current `GOAL.md` and has no registered agent. The content below describes the project's prior active state and is kept for reference; `kit/` and `copy/` outputs are preserved as archived work.

## Identity

**Project Name:** cto_new
**Mission:** Package the Agentic OS architecture as a deployable starter kit and sell it to technical buyers on cto.new. First product: Agentic OS Starter Kit at $79 CAD.
**Stage:** Packaging in progress.

---

## Vision

Engineers and CTOs building internal AI agent systems don't want to start from scratch or buy into a vendor ecosystem. The Agentic OS Starter Kit gives them a working, self-hosted, multi-agent orchestration foundation — Vera-style scheduling, file bus messaging, RFC lifecycle, two-tier guardrails, all in clean Python — that they own completely.

---

## Agent Roster

| Agent | ID | Role |
|---|---|---|
| Lead Engineer | `engineering.elias` | Packages the kit: strips personal data, documents, writes README/ARCHITECTURE/CONTRIBUTING |
| CMO | `sales.cmo` | Listing copy, LinkedIn launch post |
| CFO | `finance.cfo` | Logs revenue rows when sales arrive; tracks against OS income gap |

---

<!-- PROTECTED -->
## Boundaries

- `engineering.elias` produces the kit in `workspace/cto_new/kit/`. No personal data, credentials, live Vera rules, or private workspace directories may be included.
- `sales.cmo` produces copy in `workspace/cto_new/copy/`. No external publish without Board approval (policy §1).
- The kit ships under MIT license.
- The kit includes a `hermes_lite.py` — a minimal OpenRouter wrapper (~50 lines) replacing the proprietary Hermes binary for the example agent.
- `finance.cfo` logs each sale as one row in `data/finance/stream_ledger.csv` (stream: cto_new).
- No agent lists, prices, or distributes the product without Board approval via `board_gateway`.
<!-- /PROTECTED -->

---

## Operating Principles

1. **Ship a working system, not a framework document.** The kit must run end-to-end with `python3 system/scripts/orchestrator.py` against the example agent before Elias signs off.
2. **No personal data in the kit.** Every file goes through a strip pass before packaging. Doubt = exclude.
3. **Copy is written for a skeptical CTO.** No hype, no adjectives. Feature bullets describe what runs, not what it might do.
4. **Board gates listing and first post.** Neither happens without `board_gateway` verdict.
