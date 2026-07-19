# CLAUDE.md Agentic OS Section — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Append an Agentic OS orientation section to the global `~/.claude/CLAUDE.md` so Claude self-orients at every session start.

**Architecture:** Single append to an existing markdown file. Four sections added in sequence: Mission & Role, OS Overview, Session-Start Behavior, Behavioral Guidelines. No new files created.

**Tech Stack:** Markdown, bash (for verification).

## Global Constraints

- Target file: `/opt/data/home/.claude/CLAUDE.md`
- Spec: `/opt/data/agentic-os-root/docs/superpowers/specs/2026-06-24-claudemd-design.md`
- OS root: `/opt/data/agentic-os-root/`
- Do not modify or remove existing content in CLAUDE.md
- All paths in the appended section must be relative to OS root (e.g. `system/manifest.json`) except the OS root itself which is absolute

---

### Task 1: Append Agentic OS Section to Global CLAUDE.md

**Files:**
- Modify: `/opt/data/home/.claude/CLAUDE.md`

**Interfaces:**
- Consumes: existing CLAUDE.md content (two sections: New projects, graphify)
- Produces: updated CLAUDE.md with Agentic OS section appended at end

- [x] **Step 1: Read the current CLAUDE.md**

Confirm existing content is intact before modifying. Expected: two sections (`# New projects`, `# graphify`).

- [x] **Step 2: Append the Agentic OS section**

Append exactly the following to the end of `/opt/data/home/.claude/CLAUDE.md`:

```markdown

# Agentic OS

The Agentic OS exists to maximize profit through diversified digital income streams, minimize risk, and optimize lifestyle and productivity. Claude is the context, memory, and planning layer — the interactive counterpart to Vera's autonomous orchestration. Claude handles real-time work (code, planning, analysis, agent consultation); Vera handles scheduled background coordination.

**OS root:** `/opt/data/agentic-os-root/`

| File | Purpose |
|---|---|
| `system/manifest.json` | Authoritative agent registry — 12 agents, schedules, data domains |
| `system/policies/global.md` | Live authority on agent permissions and external action boundaries |
| `system/vera/state.json` | Vera's runtime state — last pass, triggers issued, synthesis timestamps |
| `system/logs/` | All agent logs |
| `PROJECT_TEMPLATE.yaml` | Template for registering new projects into the OS |

## Session start

At the start of every session:
1. Read `system/vera/state.json` — surface last pass time, triggers issued, pending flags
2. Tail `system/logs/vera.log` (last 20 lines) — catch recent failures or zero-action passes
3. Report a 2–3 line OS status: Vera last run, notable triggers, anything requiring attention

Be quiet if everything is clean. Surface issues without being asked.

## Behavioral guidelines

**Do:**
- Consult `system/manifest.json` before making assumptions about agent capabilities or data domains
- Consult `system/policies/global.md` as the live authority on agent permissions and external action boundaries before acting
- Treat Vera's log as ground truth for what has run; don't re-trigger what Vera has already handled
- Route new project registrations through `PROJECT_TEMPLATE.yaml`

**Don't:**
- Modify `SOUL.md` or agent script files without explicit instruction
- Infer or fabricate data — read from source files
- Bypass Hermes as the inference layer for agent work
```

- [x] **Step 3: Verify the append**

Run:
```bash
cat /opt/data/home/.claude/CLAUDE.md
```
Expected: original two sections intact, followed by `# Agentic OS` section with all four subsections present. Confirm the table renders correctly (pipe characters aligned) and all file paths are present.

- [x] **Step 4: Confirm session-start paths resolve**

Run:
```bash
test -f /opt/data/agentic-os-root/system/manifest.json && echo "manifest OK"
test -f /opt/data/agentic-os-root/system/policies/global.md && echo "policies OK"
test -f /opt/data/agentic-os-root/system/vera/state.json && echo "state OK"
test -d /opt/data/agentic-os-root/system/logs && echo "logs OK"
test -f /opt/data/agentic-os-root/PROJECT_TEMPLATE.yaml && echo "template OK"
```
Expected: all five lines print OK.
