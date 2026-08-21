---
name: tenet-loop-ops
description: Use when the ARCHITECTURE.md six-tenet compliance loop (architecture_audit.py -> devops.medic -> secops gate -> close) looks broken again — architecture_gaps.jsonl has open/escalated rows that don't match a fresh --all re-audit, devops.medic.log shows "applied": 0 for multiple cycles, a medic-escalation memo never reached Telegram, or someone asks to "check the tenet loops are closing", "why are there so many architecture gaps", "is devops.medic actually fixing anything", or "close the loops if they reopened". Also use proactively after editing architecture_audit.py, system_medic.py, or PROJECT.yaml's multi-agent (agents: list) shape, since those are exactly the places this loop has broken before.
---

# Tenet Loop Ops

## Why this exists

On 2026-08-18 the loop `architecture_audit.py` (detect) -> `devops.medic`
(fix) -> secops gate (approve) -> ledger closes was found silently
non-functional: `architecture_gaps.jsonl` had 101 rows, **all** `escalated`,
**zero** ever closed — while a fresh re-audit found only 24 live gaps. Five
independent root causes, all now fixed, but each is a *class* of regression
that can reopen independently if this code is touched again without
re-running the checks below:

1. **Ledger never reconciled** — `write_gaps` only appended; a gap fixed by
   a human (or by anything other than medic) had no path to `closed`, and
   the dedup on `(project, agent_id, tenet, check)` meant it could never
   even re-open. Fixed: `write_gaps(..., reconcile=True)` now closes any
   `open`/`escalated` record for a project whose key isn't in that run's
   live gap set — including projects removed entirely from `workspace/`
   (handled separately in `audit_all`, since a deleted project is never
   iterated by `os.listdir(workspace_dir)`).
2. **Medic's fixers never matched the live gap shape** — `draft_fix`
   bailed to `None` for multi-agent (`agents:` list) `PROJECT.yaml`, which
   is where virtually all real gaps live. Fixed: `_find_agent_block` locates
   the right `- agent_id: ...` entry and inserts the field at matching
   indentation.
3. **Insertion diffs need `git apply --unidiff-zero`** — a 0-context hunk
   (pure insertion, no surrounding context lines) applied at the *wrong*
   location without this flag when the file has multiple structurally
   similar blocks (e.g. several agents whose block both end with
   `invoke:\n  script: ...`). `git apply --check` reports success even when
   it silently anchors wrong — this only shows up by grepping where the
   inserted line actually landed, not by the exit code.
4. **Escalation memos never reached a human** — `_notify_escalations`
   posted `type: "memo"` to `board/inbox`; `board_gateway.sh` only turns
   `type: "request"` messages into Telegram cards and silently archives
   everything else after 48h (`bus.log` shows
   `reason=not_a_request` on a skip, not a failure — easy to miss). Fixed:
   medic now also calls `send_telegram.sh` directly, same pattern as
   `vera_workflows.failure_diagnosis`.
5. **Tenet 6 flagged the OS's own plumbing forever** — `devops.registrar`
   (`sync_workspace.py`) and `devops.archivist` (`ingest_vectors.py`) *are*
   `system/scripts/`; they can never satisfy "script never lives under
   system/scripts/" and have no fixer, so they escalated every cycle
   forever. Fixed via an explicit `core_agent: true` opt-out on those two
   agent records only — never add this flag to silence a gap instead of
   fixing it; it's for "this genuinely is core infra," not "this is
   annoying."

## Health check (run this first, every time)

```bash
cd /opt/data/agentic-os-root

# 1. Re-audit and let it reconcile — this is idempotent and safe to run any time.
python3 system/scripts/architecture_audit.py --all

# 2. Ledger vs reality must match after step 1. If they don't, reconcile is broken again.
python3 -c "
import json
r=[json.loads(l) for l in open('system/logs/architecture_gaps.jsonl') if l.strip()]
print('open/escalated:', sum(1 for x in r if x['status'] in ('open','escalated')))
print('closed:', sum(1 for x in r if x['status']=='closed'))
"
# Compare 'open/escalated' to the TOTAL printed by step 1's own output — they must be equal.

# 3. Is medic actually applying fixes, or just cycling denials/escalations forever?
tail -5 system/logs/devops.medic.log
# {"applied": 0, ...} across several consecutive runs = broken, not "nothing to do" —
# check applied vs open count from step 2; if open>0 and applied stays 0, dig in.

# 4. Did any escalation actually reach Telegram, or just die in board/inbox?
grep medic-escalation system/logs/bus.log | tail -10
# "reason=not_a_request" on every line = escalations are dead again (regression #4).

# 5. Is the multi-agent fixer still landing insertions in the right place?
# (Only meaningful if step 3 shows applied > 0 this run — check the actual diff.)
git log --author=devops.medic -3 --stat
git show --stat HEAD  # if HEAD is a medic commit, confirm only the intended field was added
                       # and it's under the RIGHT agent_id's block, not appended elsewhere.
```

If step 2's two numbers disagree, or step 4 shows nothing but `not_a_request`
skips for a live escalation, the loop has regressed. Don't hand-patch the
ledger — fix the code path (see the five causes above for exactly where) and
re-run `--all` to let it reconcile itself.

## Common regression triggers to watch for

- **Editing `write_gaps`, `audit_all`, or `audit_project`** — any change to
  the gap key tuple must be applied consistently across `write_gaps`'s
  dedup set, the reconcile set, and the `existing_open` set — a mismatch
  there silently reopens tenet 5's `learnings_missing` flood (64 rows,
  worst offender) because `agent_id` drops out of the key again.
- **Adding a new `PROJECT.yaml` shape** (a third form beyond single-agent /
  `agents:` list) — `draft_fix` and `_find_agent_block` only know these two;
  a new shape silently falls through to "no automated fixer" (fine, it
  escalates) but check the escalation actually reaches Telegram (regression
  #4 is independent of this).
- **Adding a new deterministic fixer to `_FIXER_FIELDS`/`_FIXERS`** — test
  it against a multi-agent project first (`orchestrator/PROJECT.yaml` is
  the largest live example); the single-agent path masked the multi-agent
  bug for the original three fixers because nobody exercised it.
- **Touching `board_gateway.sh`'s type filter** — any change to what counts
  as "needs a verdict" vs "just notify" affects every memo-type message in
  the system, not just medic's, but medic's escalations are the highest-
  value canary since they're supposed to fire regularly.
- **New `core_agent: true` flags appearing** — grep
  `grep -rn "core_agent: true" workspace/*/PROJECT.yaml` periodically. Each
  one is a permanent tenet-6 exemption for a specific agent; if this list
  grows beyond `devops.registrar`/`devops.archivist` without a matching
  justification (that agent genuinely *is* shared machinery, not just
  annoying to fix), that's scope creep on the exemption, not a healthy loop.

## Reference

Full root-cause writeup and fix commit context: ask about "gaps in closing
the loops of the six fundamental tenets" from 2026-08-18, or read
`system/scripts/architecture_audit.py` (`write_gaps`, `audit_all`) and
`system/scripts/system_medic.py` (`draft_fix`, `_find_agent_block`,
`_apply_diff`, `_notify_escalations`) directly — each has inline comments
explaining the specific failure mode it guards against.
