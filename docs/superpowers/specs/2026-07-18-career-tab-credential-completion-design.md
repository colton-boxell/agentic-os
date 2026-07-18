# Career Tab + Credential Completion System — Design Spec

**Date:** 2026-07-18
**Status:** Approved

## Overview

Replace the fixed-width `CareerPanel` right rail with a full-width `career` center tab. Add interactive checkboxes to milestones so credential completions are written back to `ROADMAP.yaml`, logged to an audit trail, and cascaded to downstream docs via a Vera trigger.

---

## 1. UI

### Changes to existing files

- `src/App.tsx` — remove `<CareerPanel />` from the right rail; add `'career'` to the tab nav (label: `"career"`); render `<CareerTab />` when `centerTab === 'career'`
- `src/state/store.ts` — extend `centerTab` union: `'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career'`

### New component: `src/components/career/CareerTab.tsx`

Replaces `CareerPanel`. Full center-panel width.

**Layout:**
- Milestones grouped under phase headers: `apprentice → red_seal_prep → post_red_seal → contracting → backlog`
- Each milestone card: checkbox (left), name, target date, prerequisites, actions list, notes
- Checkbox states: unchecked = `pending`/`open`, indeterminate = `in_progress`, checked = `done`
- Clicking cycles: `pending → in_progress → done → pending`
- Locked/dimmed state for milestones whose prerequisites are not yet `done`
- Optimistic update on click; spinner overlay while PATCH in-flight; revert + error toast on failure

`CareerPanel.tsx` is deleted (fully superseded).

---

## 2. Bridge endpoint

**`PATCH /api/career/roadmap/:id`**

Request body: `{ "status": "pending" | "in_progress" | "done" }`

Steps (in order, synchronous):

1. Read `workspace/career/credentials/ROADMAP.yaml`
2. Find milestone by `id`; reject with 404 if not found
3. Validate status value; reject with 400 if invalid
4. Update the `status` field in the YAML via line-level string replacement (preserve comments and formatting)
5. Write ROADMAP.yaml back atomically (write to `.tmp`, rename)
6. Append to `data/career/credential_completions.jsonl`:
   ```json
   {"id":"<id>","name":"<name>","status":"<new>","prev":"<old>","at":"<ISO>"}
   ```
7. If new status is `done`: write `data/career/milestone_completed.json` → `{"id":"<id>","name":"<name>","at":"<ISO>"}`
   If reverting from `done` to anything else: delete `data/career/milestone_completed.json` if it exists
8. Return the full updated roadmap (same JSON shape as GET `/api/career/roadmap`)

**Error handling:** any file I/O failure returns 500 with `{ "error": "<message>" }`; no partial writes (ROADMAP.yaml is only written if validation passes).

---

## 3. Vera rule

New rule appended to `system/vera/rules.yaml`:

```yaml
- id: credential_completed
  priority: 5
  trigger:
    type: file_nonempty
    path: data/career/milestone_completed.json
  action:
    type: hermes_workflow
    workflow: credential_completed
  reason: "Credential marked done — cascade to STRATEGY.md, career memory, Telegram"
  throttle_minutes: 5
```

---

## 4. Hermes workflow: `credential_completed`

New entry in the Hermes workflow registry. Steps:

1. Read `data/career/milestone_completed.json` → get `id`, `name`, `at`
2. Read `workspace/career/credentials/ROADMAP.yaml` — check if all milestones in the completed milestone's `phase` are now `done`; if so, update the `phase_line` comment in `STRATEGY.md` to reflect the new active phase
3. Append to `memory/long-term/career.md`: `"[<date>] Credential completed: <name>"`
4. Send Telegram notification: `"✅ Credential earned: <name>"`
5. Delete `data/career/milestone_completed.json` (clears the Vera trigger for the next completion)

---

## 5. Data flow

```
User clicks checkbox
  → PATCH /api/career/roadmap/:id
      → ROADMAP.yaml updated          (source of truth)
      → credential_completions.jsonl  (audit trail)
      → milestone_completed.json      (Vera flag, if done)
      → returns updated roadmap
  → UI re-fetches, confirms checkmark (or reverts on error)

Next Vera pass (≤10 min)
  → file_nonempty trigger fires credential_completed workflow
      → STRATEGY.md phase_line updated if phase unlocked
      → memory/long-term/career.md appended
      → Telegram notification sent
      → milestone_completed.json deleted
```

---

## 6. Files touched

| File | Change |
|---|---|
| `workspace/mercurial_dashboard/src/App.tsx` | Remove CareerPanel; add career tab to nav + render |
| `workspace/mercurial_dashboard/src/state/store.ts` | Extend centerTab union |
| `workspace/mercurial_dashboard/src/components/career/CareerTab.tsx` | New — full career tab component |
| `workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx` | Deleted |
| `workspace/mercurial_dashboard/server/agentic-bridge.mjs` | Add PATCH `/api/career/roadmap/:id` handler |
| `system/vera/rules.yaml` | Append `credential_completed` rule |
| `data/career/credential_completions.jsonl` | Created on first completion (runtime artifact) |
| `data/career/milestone_completed.json` | Created/deleted at runtime (Vera flag) |
