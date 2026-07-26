---
name: cross-module-contract-check
description: Use when writing or reviewing a spec/plan/implementation that claims new code is compatible with another module's existing parsing logic, regex, schema, or format — phrases like "matches X's existing sentinel/pattern", "reuses Y's validation", "same shape as Z's format", "Iris-safe", "already recognized by". Also use during a final whole-branch/SDD review of any such claim. Requires an empirical check against the REAL other-module code, not an assumption. Trigger even if the claim looks obviously correct — that's exactly how the reference bug slipped past 4 task-level reviews.
---

# Cross-Module Contract Check

## Why this exists

On the kanban backlog pipeline (2026-07-23/25), a spec asserted new code
"uses the same `<!-- human-locked -->` sentinel Iris already recognizes — no
Iris code change needed." The implementation added a label inside the
delimiter (`<!-- human-locked: agent-intake -->`). Iris's actual regex
(`system/scripts/iris_plan.py`'s `LOCKED_RE`) only tolerates whitespace
between `human-locked` and `-->` — the label broke the match completely.
`extract_locked` found **zero** blocks. Every task approved through this
pipeline would have been silently unprotected from Iris's next rewrite and
could be dropped or corrupted — a real data-loss path.

Four separate task-level reviews approved this, because each one checked
"does the code match its brief" — internal consistency. None of them
independently verified the brief's own premise (that the sentinel would
actually match Iris's regex) against Iris's real code. Only the final
whole-branch review caught it, by literally importing `iris_plan.py` and
running the real regex against the real generated string.

## The rule

Whenever a spec, plan, task brief, or diff contains a claim of the shape:

> "this matches/reuses/is compatible with/is recognized by \<other
> module\>'s existing \<parsing logic / regex / schema / validator /
> format\>"

that claim is **not verified** until someone has run the *actual* code from
that other module against the *actual* string/data this feature produces —
not read the other module's source and eyeballed compatibility, not trusted
that the spec author checked it, not proven by round-trip identity alone
(`restore(extract(x)) == x` is trivially true if `extract` found *nothing* —
prove a positive match count, not just idempotence).

## Checklist

- [ ] Find the exact other-module function/regex/schema being claimed as
      compatible. Read its real, current source — not a description of it,
      not a memory of what it does.
- [ ] Write (or run inline) a check that imports/calls that real function
      against a real string/value built by *this* feature's actual code path
      (not a hand-simplified stand-in).
- [ ] Assert a **positive** result — a match was found, a block was
      extracted, a field validated — not just that nothing broke. A check
      that can pass vacuously (empty result, zero matches) is not sufficient
      evidence.
- [ ] If this is a final whole-branch/SDD review: do this yourself,
      empirically, in the review — do not accept a task report's claim of
      compatibility as verified just because earlier task reviews approved
      the code against its own brief.
- [ ] If this is spec-writing: add the empirical check as its own explicit
      plan/task step (a real test, not "should be compatible" prose) so a
      later implementer's TDD cycle actually exercises it.

## Reference

See memory `feedback_sdd_final_review_empirical_contracts.md` for the full
incident. See `docs/superpowers/scripts/sdd-review-diff` for a related tool
(auto-resolves the correct diff base on this shared branch — a separate
lesson from the same session).
