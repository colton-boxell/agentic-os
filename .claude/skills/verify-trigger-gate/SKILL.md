---
name: verify-trigger-gate
description: Use when a "done when" bar in a plan or GOALS.md claims an autonomous cron/trigger chain works — e.g. "Vera picks up the approval and runs the publish script on its own", "confirm the daemon triggers without a human in the loop" — and you need to actually prove it, not just observe that the end artifact exists (a post went live, a file got written). Also use whenever someone reports a Vera rule (flag_newer_than_state, data_stale, etc. in system/vera/rules.yaml) "isn't firing" or "fired but nothing happened", since the fix and the proof use the same log cross-check. The core risk this catches: a human or a Claude session hand-runs the target script while verifying a change, which produces an identical-looking result to the autonomous path but proves nothing — and can even erase the evidence (the trigger flag) that the real mechanism was ever tested. Trigger this proactively any time a plan file is about to be marked DONE for a "runs on its own" / "no manual step" requirement.
---

# Verify Trigger Gate

## Why this exists

On 2026-08-26, a Chinook Brief post went live on LinkedIn linking to a live
page — the literal GOAL.md bar. But digging into *how* it went live surfaced
that a Claude Code session had run `chinook_publish.sh` by hand one minute
after the real Telegram approval landed, to sanity-check a change. The script
deletes its own trigger flag on completion, so by the time Vera's next
scheduled pass came around there was nothing left to pick up — the pass's log
showed zero trace of the rule, looking exactly like a silent bug rather than
what it actually was: the test never ran. The artifact (a live post) was
real; the claim it was meant to prove (Vera did this unassisted) was not.

This is a general trap, not a chinook-specific one: any time a human or an
agent is in the same session that's watching for a trigger to fire, the
temptation to "just run it and see" is strong, and it silently invalidates
the exact thing being tested. The fix isn't to stop testing that way — hand-
running a script to check it works is normal and correct — it's to keep the
verification claim honest about what was actually observed.

## The check, in order

Don't skip straight to "did the artifact appear" — that's necessary but not
sufficient. Confirm the *mechanism* fired.

### 1. Find the trigger definition

Locate the rule that's supposed to fire (usually `system/vera/rules.yaml` for
this OS, or the equivalent cron/webhook/queue config elsewhere). Note:
- What condition it watches (a flag file's mtime vs a recorded state key, a
  data-staleness window, a queue depth, etc.)
- What it does when it fires, and whether that action **consumes or clears
  its own trigger condition** — many do, deliberately, to avoid refiring
  forever (see `orchestrator.py`'s `flag_newer_than_state`: it compares the
  flag file's mtime against `state.<state_key>`, and nothing advances that
  state key except the triggered script deleting the flag itself). If the
  action clears the evidence on success, that's exactly the mechanism that
  can make a manual run invisible to a later autonomous check — flag it as a
  reason to be extra careful about ordering.

### 2. Check the scheduler's own log for the firing, not just the outcome

Find the log line where the orchestrator/cron pass actually evaluated the
rule and queued or triggered the action — e.g. `vera.log`'s
`[chinook_approved] trigger_script — ...` and the following `Triggering
<agent> via <script>` line. A pass log that lists other rules as
`queued`/`throttled` but is simply silent on the rule you care about is a
strong signal the trigger's precondition (the flag, the stale file, whatever)
was already gone by the time that pass ran — not that the rule logic is
broken. Compare the *timestamp* of the pass against the timestamp of whatever
should have set the trigger; if a scheduled pass should have run in between
and didn't mention the rule, that's the tell.

### 3. Cross-check for a hand-run that beat the scheduler to it

This is the step most people skip. Look for evidence that a human or agent
ran the target script directly, ahead of the scheduler:
- Grep the relevant lock file's mtime (`system/locks/<name>.lock` in this
  OS) against the scheduler's actual run times (crontab, systemd timer,
  whatever fires the pass). If the lock was touched at a time that doesn't
  line up with any scheduled pass, something else ran it.
- Grep Claude Code session transcripts for a direct invocation. In this
  environment, sessions live at
  `/opt/data/home/.claude/projects/-opt-data-agentic-os-root/*.jsonl`; a
  quick way to find the culprit:
  ```python
  import json, glob
  target_script = "chinook_publish.sh"   # swap in whatever you're checking
  for path in glob.glob('/opt/data/home/.claude/projects/-opt-data-agentic-os-root/*.jsonl'):
      with open(path) as fh:
          for line in fh:
              try: obj = json.loads(line)
              except Exception: continue
              content = obj.get('message', {}).get('content')
              if not isinstance(content, list): continue
              for c in content:
                  if c.get('type') == 'tool_use' and c.get('name') == 'Bash':
                      cmd = c.get('input', {}).get('command', '')
                      if target_script in cmd:
                          print(path, obj.get('timestamp'), cmd[:150])
  ```
  Match its timestamp against the trigger's timestamp (e.g. the Telegram
  approval log line) — a hand-run within a minute or two of the real trigger
  is the giveaway, not a coincidence.
- Also check plain shell history (`~/.bash_history`) for the same script name
  if the environment has one.

If you find a hand-run that predates the scheduler's next pass, the "done
when" bar is **not proven**, however good the artifact looks. Say so plainly
rather than letting a real-looking result stand in for the untested claim.

### 4. Do a clean retest

- Recreate the trigger condition exactly the way the real system would (e.g.
  write the same flag file the daemon writes, with the same content) —
  don't shortcut by calling the target script yourself.
- Before touching anything, confirm the retest can't cause a duplicate
  side effect if it does fire twice (check for an idempotency marker like a
  `.posted`/`.done` file the downstream script already honors). This lets you
  safely re-trigger a chain that already ran for real once, without a second
  real-world action (a duplicate social post, a duplicate email, a duplicate
  charge).
- Then **do nothing else**. Let the next real scheduled pass run on its own.
  If you don't have a way to wake yourself for it, tell the user when the
  next pass is due and ask them to prompt you to check afterward, rather
  than pretending to wait.

### 5. Confirm the clean run end-to-end

Once the scheduled pass has run, check three things, not just one:
1. The scheduler's log shows the rule queued/fired at that pass's timestamp
   (step 2, but now with nothing that could have consumed the flag early).
2. The trigger condition was actually consumed by the run (the flag is gone,
   the state key advanced) — proving the *script* is what cleared it, not a
   stray manual invocation.
3. A structured execution log (`events.jsonl` / `emit_event` in this OS, or
   whatever the target script's own audit trail is) shows the run's steps
   completing with a clean exit code, not just that a process launched.
   `vera.log` only proves Vera *started* the background job; a real "it
   worked" needs the job's own completion record.

## Reporting the result

State the finding as an event with a timestamp and a run/session id, not a
vague "it works now" — e.g. "the 23:00:02 cron-scheduled pass queued
`chinook_approved` and triggered `chinook_publish.sh` (run_id `fb1217fb...`),
which completed with `exit_code=0` per `events.jsonl`, with no manual
invocation in between." That level of specificity is what makes the claim
falsifiable (and worth someone else trusting) rather than a restatement of
the artifact.

If a plan file or GOALS.md has a "done when" entry for this, update it in
the same pass — mark it PROVEN only once step 5 above is satisfied, and if a
prior attempt was contaminated (steps 1–3 found a hand-run), leave that
history in the note rather than quietly overwriting it — it's useful context
for the next person who has to debug why the mechanism looked broken.
