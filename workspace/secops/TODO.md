# SecOps Gate — TODO

## Status: ACTIVE (v0.3.0, 2026-08-14)

Colton approved the policy directly (extending it to cover outreach — see
`system/policies/global.md` §1) rather than via a separate DRILLS.md review
cycle; the draft this gate was staged from is merged in and deleted.

## Activation Checklist

- [x] Colton approves the policy (extended beyond the original draft to
  cover outreach — email_send/outreach_contact/content_publish, gated on
  consent_basis)
- [x] `system/policies/global.md` updated to v0.3.0
- [x] `SECOPS_SHADOW` confirmed unset — was never set in the
  network-coordinator systemd unit or `.env`, verified 2026-08-14
- [ ] dealwork.ai Tier A allowlist entries un-commented in `action_allowlist.yaml`
  (separate decision — dealwork.ai Board registration approval required first)
- [ ] Outreach allowlist entries (content_publish/email_send/outreach_contact,
  templates in `action_allowlist.yaml`) un-commented once the underlying
  accounts exist — ESP signup + domain auth, Postiz OAuth connect (neither
  built yet, see GOAL.md priorities)

## Known Open Items

- `secops.lead` authority `gate_tier_a` is a new manifest value; sync_workspace.py
  will register it but nothing enforces the label until the policy activates
- Reviewer matrix entry for `secops.lead` added in WP7 — confirm after next Vera pass
