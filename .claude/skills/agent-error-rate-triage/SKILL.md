---
name: agent-error-rate-triage
description: Use whenever someone asks why an agent, script, or cron job "keeps failing," "has a high error rate," "is throwing errors," or points at a specific agent id (e.g. "why does secops.lead have so many errors") after looking at the Mercurial dashboard's activity tab, system/logs/events.jsonl, or devops.medic/system_medic alerts. Also use proactively when system/logs/events.jsonl or the /api/activity endpoint shows any agent's outcome=error rate above ~20% over its last 7 days — that is not normal background noise in this OS and almost always traces to one specific bug, not "flaky infra." Do not stop at "exit_code=1" from events.jsonl — that field never contains the real reason, only this skill's method finds it.
---

# Agent Error-Rate Triage

## Why this exists

On 2026-09-03, `secops.lead` and `secops_gateway` showed 67.8% and 57.5%
error rates in `events.jsonl` over a 35-day window (2,049 and 847 runs).
The event log's `detail` field said only `exit_code=1` on every failure —
useless on its own. The real cause took five steps to find, all of which
generalize to any future "agent X keeps failing" question in this OS:

1. **One script can appear under two+ agent ids.** `secops_gateway.sh` runs
   both as `secops_gateway` (cron, self-minted `AOS_AGENT_ID` = script
   basename) and as `secops.lead` (Vera-triggered, `AOS_AGENT_ID` set
   explicitly by `system/vera/rules.yaml`'s `action.agent` field). Triaging
   only one of the two ids will miss half the picture — always check
   `system/manifest.json`'s `automation.script`, `crontab -l`, *and*
   `rules.yaml`'s `action.script`/`action.agent` for every id that could
   point at the same file.
2. **`exit_code=1` under `set -euo pipefail` is often a false alarm, not a
   real failure.** The specific footgun that hit `secops_gateway.sh`: a
   bare `[[ cond ]] && cmd` as the *last statement* of a function or script.
   When `cond` is false, `cmd` never runs, and the statement's own exit
   status (1, "false") becomes the function's/script's exit status — under
   `set -e` that kills the run and gets logged as `outcome: error`, even
   though nothing actually went wrong. This fires hardest on scripts whose
   normal-case condition is usually false (e.g. "is there anything to
   process" when the inbox is normally empty), which is exactly why it can
   produce a 60-70% error rate instead of an occasional blip.
3. **A second, compounding bug can make the first one fire far more than
   intended.** Here, `orchestrator.py`'s `file_nonempty` Vera trigger only
   knew how to check a marker *file*; pointed at a directory, `st_size`
   is never small enough to read as empty, so the rule fired on nearly
   every Vera pass instead of only when the directory actually had
   messages. Always check whether the failing script's *trigger* is
   over-firing, not just whether the script itself has a bug.
4. **Check `git log` for the affected script before assuming it's still
   broken.** These bugs get root-caused and fixed in normal development;
   the dashboard's activity view or `events.jsonl` reflects history, not
   necessarily current state. `git log --oneline -- <script>` and
   `git show <commit> -- <script>` will show if this is already fixed.
5. **Confirm with a before/after split at the fix commit's timestamp**, not
   just "the code looks fixed now" — a script can be patched but still
   failing for an unrelated reason, or the fix might not have had a chance
   to run yet (cron/Vera intervals mean it can be an hour or more before a
   post-fix data point exists).

## Triage steps

```bash
cd /opt/data/agentic-os-root

# 1. Get the real numbers and the (useless but confirmatory) detail field.
python3 -c "
import json, collections
target = 'AGENT_ID_HERE'
total = err = 0
details = collections.Counter()
for l in open('system/logs/events.jsonl'):
    try: e = json.loads(l)
    except: continue
    if e.get('agent') != target or e.get('op') != 'run_end': continue
    total += 1
    if e.get('outcome') == 'error':
        err += 1
        details[e.get('detail', '')] += 1
print(f'{target}: {total} runs, {err} errors ({err/total*100:.1f}%)' if total else 'no runs')
for d, c in details.most_common(5): print('  ', c, repr(d))
"

# 2. Find every id/script pairing this agent could be running under.
grep -A3 "\"AGENT_ID_HERE\"" system/manifest.json          # automation.script, if any
crontab -l | grep -i "AGENT_ID_HERE\|<script-basename>"    # direct cron entries
grep -B2 -A2 "agent: AGENT_ID_HERE" system/vera/rules.yaml  # Vera-triggered invocations

# 3. Read the actual script. Look specifically for:
#    - `set -e`/`set -euo pipefail` at the top
#    - any bare `[[ cond ]] && cmd` (or `test ... && cmd`) as the LAST line
#      of a function or the script itself — that's the footgun from #2 above
#    - `with_lock` usage (system/scripts/lib/common.sh) — a lock miss exits 0
#      ("skipping this run"), NOT an error, so it's not usually the cause,
#      but confirm rather than assume
grep -n "^set -" system/scripts/<script>.sh
grep -n "&&" system/scripts/<script>.sh | grep -v "^\s*#"

# 4. Check for a not-yet-reflected fix.
git log --oneline -- system/scripts/<script>.sh
git show <commit> -- system/scripts/<script>.sh

# 5. If a fix commit exists, split the error rate at its timestamp to confirm
#    (adapt the cutoff and target agent list from step 1's script):
python3 -c "
import json, datetime
cutoff = datetime.datetime.fromisoformat('<FIX_COMMIT_ISO_TS>')
before = [0, 0]; after = [0, 0]  # [total, errors]
for l in open('system/logs/events.jsonl'):
    try: e = json.loads(l)
    except: continue
    if e.get('agent') != 'AGENT_ID_HERE' or e.get('op') != 'run_end': continue
    ts = datetime.datetime.fromisoformat(e['ts'])
    bucket = before if ts < cutoff else after
    bucket[0] += 1
    if e.get('outcome') == 'error': bucket[1] += 1
for label, (t, err) in (('before', before), ('after', after)):
    print(f'{label}: {t} runs, {err} errors ({err/t*100:.1f}%)' if t else f'{label}: no runs yet')
"
```

If step 5 shows zero runs "after" the fix, that's not a failure to verify —
it means the trigger (cron interval, Vera throttle) hasn't fired again yet.
Note the next expected run time (from `crontab -l` or the rule's
`throttle_minutes` in `rules.yaml`) rather than declaring it fixed on faith.

## Common root causes, ranked by how often they've actually been the answer

1. **`set -e` + a benign-false-condition-as-last-statement** (the bug above).
   Grep every script for this pattern proactively when adding new
   `set -euo pipefail` automation — it is an easy trap to reintroduce.
2. **Over-firing trigger** (Vera `rules.yaml` condition matching more often
   than intended) inflating a script's run count and, if the script has any
   flakiness at all, its absolute error count along with it.
3. **Genuine external dependency failure** (API rate limit, missing file,
   bad credential) — check `detail` for anything other than `exit_code=1`
   first; a non-generic detail string usually means this, not #1 or #2.
4. **Lock contention** — rare as a real cause since `with_lock` exits 0 on a
   miss, but confirm the script in question actually uses the shared
   `with_lock` helper and hasn't rolled its own broken locking.

## Reference

`system/scripts/lib/common.sh` — `emit_event`, `_aos_emit_run_end`,
`with_lock`. `system/scripts/secops_gateway.sh` and commit `8c8dd18`
("fix(devops.medic): secops_gateway set -e crash...") are the canonical
worked example for the whole method above.
