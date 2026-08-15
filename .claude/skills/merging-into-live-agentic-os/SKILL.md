---
name: merging-into-live-agentic-os
description: Use when merging a long-lived worktree branch (SDD plan, multi-day feature) back into master in this repo — master is a live production checkout with autonomous cron agents (Vera, orchestrator, sales/research pipelines, etc.) writing to manifest.json, state.json, and log/memory files continuously. A naive `git merge`/`git checkout master` risks colliding with or discarding an agent's in-flight uncommitted write. Trigger on any "merge locally" step of finishing-a-development-branch when the target is this repo's master.
---

# Merging into a Live Agentic OS

## Why this exists

On the 2026-08-15 architecture-tenets merge, `master`'s working tree had 13+
uncommitted files when the merge started — live writes from Vera, the
orchestrator's learnings-routing cycle, sales/research pipelines, all
mid-flight. The feature branch's own commits touched two of the same files
(`system/manifest.json`, `system/pending_registration.json`). A plain
`git merge` on a dirty tree, or a careless `git stash pop`, would have either
been refused outright or silently produced a corrupted merge of two
unrelated JSON writers. Handling it correctly required stashing, merging
clean, then hand-reconciling — including discovering that one append-only
log (`workspace/orchestrator/MEMORY.md`) had **forked**: a live cron process
kept appending to the file *after* it was stashed away, so the stash held a
longer history than the reverted-then-re-appended working copy.

None of this is covered by the generic `finishing-a-development-branch`
skill, which assumes a normal single-writer repo.

## Procedure

**1. Before merging, check what's live.**
```bash
git status --short
```
If non-empty, this is not idle scratch — it's other agents' in-progress
work (cron runs every few minutes in this OS). Never `git checkout --`,
`git reset --hard`, or otherwise discard it to get a clean tree.

**2. Diff the incoming branch against the merge base to see what will collide.**
```bash
git diff <merge-base>..<feature-branch> --stat -- <files-that-are-currently-dirty>
```
If the feature branch touches the same files that are live-dirty
(`system/manifest.json` and `system/pending_registration.json` are the
usual suspects — nearly every agent registration/sync touches them), expect
a conflict at stash-reapply time, not merge time.

**3. Stash the live state, using the standard safe protocol** (never a bare
`git stash` / `git stash pop`):
```bash
git stash push -u -m "merge-holdout-$(date +%s)"
git stash list --format='%H %gs'   # capture the SHA
```

**4. Merge into the now-clean tree, run the test suite, verify green.**
If the merge fails or tests fail here, the working tree is still clean and
recoverable — investigate before touching the stash.

**5. Reapply with `git stash apply <sha>` (never `pop`, so a bad reapply
doesn't lose the stash).** Expect one of three outcomes per file:
- Clean auto-merge — done, nothing to do.
- **Conflict in a JSON state file** (`manifest.json`, `pending_registration.json`,
  `*/state.json`): read both sides of the `<<<<<<< Updated upstream` /
  `>>>>>>> Stashed changes` markers. These are almost always additive on one
  side (your branch adding a new agent/field) and a live-data update on the
  other (a timestamp, a counter, a pending list) — resolve by hand, keeping
  both changes when they don't overlap, or preferring the more-recent
  timestamp when they do. Validate after: `python3 -m json.tool <file>`.
- **A file that git refuses to reapply at all** ("local changes would be
  overwritten"): this means a live process wrote to it *after* your stash
  reverted it to HEAD — a real fork, not a false conflict. Compare
  `git show <stash-sha>:<file>` against the current working copy:
  - If one is a strict prefix/subset of the other with matching tail
    content, take the superset (no information lost, safe union).
  - Otherwise, escalate — don't guess at reconciling unfamiliar live-agent
    state; this is not your work to interpret.
  - After resolving, `git checkout -- <file>` to reset to HEAD **before**
    retrying `git stash apply <same-sha>` — git needs a clean file at that
    path to do its own 3-way merge on the next attempt; a conflicting
    manually-edited file will block reapply of every other file's changes
    too.

**6. Once everything reapplies clean, `git add` the resolved conflicts only**
(`git add <conflicted-file>` — not `-A` yet), then **unstage everything**
with a plain `git reset`. The restored live-agent state is not your work —
do not commit it under your own authorship. Leave it exactly as ordinary
uncommitted churn, matching how it looked before you ever ran `git stash
push`. The next cron cycle or agent commits it normally, on its own
schedule.

**7. Drop the stash only after confirming `git status --short` matches
what it was before step 3** (same file list, same nature of changes — content
may have advanced a line or two if a cron cycle ran during your merge, that's
expected and fine).

**8. Worktree cleanup**: if the worktree was created via the native
`EnterWorktree` tool and you already called `ExitWorktree(action: "keep")`
before merging (required, since merging must happen from the main checkout,
not from inside the worktree-isolated session), `ExitWorktree(remove)`
afterward will no-op — the session no longer tracks that worktree. Use plain
git instead, from the main checkout:
```bash
git worktree remove <path>
git worktree prune
git branch -d <feature-branch>
```

## Red flags

| Thought | Reality |
|---|---|
| "The working tree is dirty, let me stash-pop, merge, then figure it out" | Use `apply`, not `pop`, until you've verified the reapply succeeded — `pop` deletes the stash on any exit code, including partial failure. |
| "This JSON conflict is annoying, I'll just take my branch's version" | The other side is live agent state — usually a timestamp or counter nobody else is tracking outside this file. Read both sides before picking. |
| "The stash apply failed on file X, so nothing happened" | Check `git status` — earlier files in the same apply often *did* land before the failure. Re-diff everything, don't assume atomicity. |
| "This should be committed so the merge is fully 'done'" | Live agent state was never yours to commit. Restore it to uncommitted, walk away, let its owner commit it on schedule. |
