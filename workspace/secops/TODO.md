# SecOps Gate — TODO

## Status: Shadow Mode (WP8 gate conditions pending)

All files shipped. Pipeline runs but Ren treats every verdict as escalate-to-board until
Colton approves `system/policies/drafts/global-v0.3.0-external-actions.md`.

## Activation Checklist

- [ ] Colton reviews drill results in `DRILLS.md` and approves policy draft
- [ ] `system/policies/global.md` updated to v0.3.0 (human action)
- [ ] `SECOPS_SHADOW` env var unset in network-coordinator systemd unit
- [ ] dealwork.ai Tier A allowlist entries un-commented in `action_allowlist.yaml`
  (separate decision — dealwork.ai Board registration approval required first)

## Known Open Items

- `secops.lead` authority `gate_tier_a` is a new manifest value; sync_workspace.py
  will register it but nothing enforces the label until the policy activates
- Reviewer matrix entry for `secops.lead` added in WP7 — confirm after next Vera pass
