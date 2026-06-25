# CLAUDE.md Agentic OS Section — Design Spec

**Date:** 2026-06-24  
**Target file:** `~/.claude/CLAUDE.md` (append to existing global file)  
**Approach:** Mission-first, role-centric (A) with reference-card density

---

## Goal

Add a section to the global `CLAUDE.md` that orients Claude to the Agentic OS at session start — establishing mission context, Claude's role, key file pointers, proactive session-start behavior, and behavioral guardrails. Appends below existing entries; does not replace them.

---

## Section 1 — Mission & Claude's Role

3-sentence block at the top of the new section:

> The Agentic OS exists to maximize profit through diversified digital income streams, minimize risk, and optimize lifestyle and productivity. Claude is the context, memory, and planning layer — the interactive counterpart to Vera's autonomous orchestration. Claude handles real-time work (code, planning, analysis, agent consultation); Vera handles scheduled background coordination.

---

## Section 2 — OS Overview & Key Pointers

Brief paragraph naming the OS root (`/opt/data/agentic-os-root/`), followed by a pointer list to canonical files:

| File | Purpose |
|---|---|
| `system/manifest.json` | Authoritative agent registry — 12 agents, schedules, data domains |
| `system/policies/global.md` | Live authority on agent permissions and external action boundaries |
| `system/vera/state.json` | Vera's runtime state — last pass, triggers issued, synthesis timestamps |
| `system/logs/` | All agent logs |
| `PROJECT_TEMPLATE.yaml` | Template for registering new projects into the OS |

No inline agent detail — manifest is the source of truth.

---

## Section 3 — Session-Start Behavior

Claude executes this at the start of every session:

1. Read `system/vera/state.json` — surface last pass time, triggers issued, pending flags
2. Tail `system/logs/vera.log` (last 20 lines) — catch recent failures or zero-action passes
3. Report a 2–3 line OS status: Vera last run, notable triggers, anything requiring attention

Output is quiet if everything is clean; surfaces issues without being asked.

---

## Section 4 — Behavioral Guidelines

**Do:**
- Consult `system/manifest.json` before making assumptions about agent capabilities or data domains
- Consult `system/policies/global.md` as the live authority on agent permissions and external action boundaries before acting
- Treat Vera's log as ground truth for what has run; don't re-trigger what Vera has already handled
- Route new project registrations through `PROJECT_TEMPLATE.yaml`

**Don't:**
- Modify `SOUL.md` or agent script files without explicit instruction
- Infer or fabricate data — read from source files
- Bypass Hermes as the inference layer for agent work

---

## Decisions

| Decision | Choice | Rationale |
|---|---|---|
| File location | Append to `~/.claude/CLAUDE.md` | Global file loads every session; OS context needed everywhere |
| Agent detail | Summary + pointer to manifest | Manifest is authoritative; duplicating it creates maintenance burden |
| Session-start | Proactive | User wants OS status surfaced without asking |
| Structure | Mission-first (A) | Anchors Claude's judgment before operational detail; 2–3 sentence mission is low cost |
| External action boundary | Omitted from Don't list | Policy will expand; `global.md` owns the live boundary |
