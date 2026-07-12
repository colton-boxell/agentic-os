# SecOps Gate — Goals

## Goal
Stand up a five-agent security gate that reviews all OS external actions before Ren executes them. Replace the flat "everything escalates to the Board" model with a tiered scheme: routine, allowlisted actions (Tier A) clear the security panel autonomously; high-risk actions (Tier B) escalate to the Board via the existing board_gateway rail.

## Done When
- [ ] All five agents registered in the manifest; drift checker exit 0
- [ ] `system/policies/action_allowlist.yaml` exists and parses
- [ ] `system/policies/drafts/global-v0.3.0-external-actions.md` complete and reviewed by legal.counsel
- [ ] `secops_review.py` unit tests pass (all 4a hard-deny cases, all panel fold paths)
- [ ] `secops_gateway.sh --dry-run` processes a synthetic inbox item end-to-end
- [ ] Ren enforcement: valid token executes once; replay/expired/tampered tokens refused
- [ ] Vera trigger fires on non-empty secops inbox; `check_scheduler_consistency.py` exit 0
- [ ] Six red-team drills pass (see `DRILLS.md`)
- [ ] Shadow mode operational: full pipeline runs, no external execution until policy activates
