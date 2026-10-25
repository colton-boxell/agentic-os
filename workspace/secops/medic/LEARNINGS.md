# System Medic — LEARNINGS.md

## Proposed Rules for Vera Review

*No learnings proposed yet — awaiting first flagged instances.*

## Validated Learnings

1. **Medic was tenet-only and effectively unscheduled — it had no way to
   see a crashed script.** Before 2026-09-01, `system_medic.py` read only
   `architecture_gaps.jsonl` (missing PROJECT.yaml fields); its only trigger
   was the `medic_repair` Vera rule (fires on that file's mtime), and it had
   not run since 2026-08-18. Meanwhile every script sourcing
   `system/scripts/lib/common.sh` was already emitting `run_end
   outcome=error` to `system/logs/events.jsonl` on crash — 844 such failures
   across 7 agents in the 7 days before this was noticed, zero alerts.
   `chinook_daily.sh`'s 2026-09-01 crash (see
   `workspace/chinook_site/LEARNINGS.md` item 4) sat unalerted the same way.
   Fix: `sweep_runtime_failures()`, called every `*/30 * * * *` alongside
   the tenet-gap cycle, tails `events.jsonl` from a saved byte offset and
   batches new failures into the same board-memo + Telegram delivery path
   the tenet-gap escalation already used (`_notify`, shared by both lanes).
2. **A per-run alert on a chronically-broken agent is not useful — it's
   noise that trains the human to ignore Telegram.** `secops.lead` alone
   produced 69 `run_end outcome=error` events/day. The sweep suppresses an
   agent it already alerted on within the last 24h (`alerted` map in
   `data/secops/medic_runtime_state.json`), so a chronic failure surfaces
   once a day, not every 30 minutes.
3. **Alerting is not repair — approved 2026-09-01 to let medic draft an
   actual fix via `claude -p`, capped at 1 build/day, global, gated only by
   a human `merge <branch>` reply, never by `self_modify`.** Reuses
   `chinook_monthly.py`'s exact pattern (a trigger flag at
   `data/vera/medic_repair_build_flag`, picked up by
   `telegram_daemon.py`'s existing `BuildManager` on its ~25s poll loop) —
   `chinook_monthly.py`'s own docstring already states why this must be
   reused rather than forked: a second concurrent `claude -p` process
   collides with BuildManager's single worktree/single-flight lock. The cap
   is `last_build_date` (once/day, across all agents) plus a permanent
   `build_attempted` suppression per agent (no second build for the same
   agent until a human merges or discards its branch) — without the second
   cap, medic would burn a paid build on `secops.lead` every single day
   forever. No `self_modify` pre-gate: at flag-drop time there is no diff
   yet to review, and BuildManager's worktree-branch-plus-human-merge is
   already a stronger gate than a pre-review of an empty request would be.
   This is the second paid-model carve-out (see `CLAUDE.md` §2, alongside
   the monthly Chinook Brief) — do not widen the daily cap without asking.

## Rule Adoption Process

1. **Human replies ESCALATE** with details → Agent writes proposed rule here
2. **Vera reviews** on next run → APPROVEs or REJECTs
3. **Human gates** SOUL.md integration → Rule becomes codified in SOUL.md (3 validated instances + human approval)

## Template for Proposed Rules

```markdown
### Proposed Rule: [Short Title]
**Trigger:** [What condition observed]
**Action:** [What the agent should do differently]
**Rationale:** [Why this change improves outcomes]
**Status:** [PROPOSED / APPROVED / REJECTED]
**Vera Review:** [YYYY-MM-DD]
**SOUL Integration:** [YYYY-MM-DD or N/A]
```
