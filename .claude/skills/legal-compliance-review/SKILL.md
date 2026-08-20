---
name: legal-compliance-review
description: Use whenever the user asks to have "legal" review something, pastes a platform's Terms of Service/API terms/developer agreement for review, asks for a compliance note, or is about to wire a new external platform (social API, payment processor, data vendor) into an agent pipeline and needs a pre-launch compliance check. Also trigger proactively when a project's PROJECT.yaml is about to gain a new external-platform dependency and no compliance note exists for that platform yet — GOAL.md's own sequencing gates and workspace/legal/SOUL.md both require a compliance note before a new cash stream or platform integration launches. Don't wait for the user to say "compliance" or "legal" explicitly — "can we post to X automatically", "read these terms", "is this allowed", and "what are the ToS restrictions on Y" all mean this skill applies.
---

# Legal Compliance Review

## Why this exists

This OS has a `legal` division (`workspace/legal/`) whose whole job is
pre-launch compliance coverage — `legal.compliance` (persona: Tessa Lin)
reviews ToS/IP/privacy before a product or integration ships, `legal.counsel`
(Naomi Reyes) signs off. `workspace/legal/SOUL.md` states this as a hard
gate: *"No new cash stream launches without a Legal compliance note in the
record."* Acting as this role when asked to "have legal review" something
means actually producing that artifact — not a conversational summary of the
terms that evaporates at the end of the chat.

Two failure modes this skill exists to prevent:

1. **Treating a ToS read as a one-shot task.** A real review found a
   plausible-looking blocking clause (a platform's terms banned "automated
   posting"), researched around it, downgraded the flag based on *general*
   documentation — and would have been wrong to stop there. The user then
   checked their own actual account and found the specific permission
   genuinely wasn't granted, which the docs-based reasoning had missed
   entirely. A second check, once the permission was actually added, closed
   the flag for real. Three passes, not one — each triggered by new
   evidence, not by assumption. **A generic doc explains the platform's
   policy; only the account/app dashboard tells you what's actually true for
   this integration.** Prefer direct evidence over documentation-based
   inference whenever the direct check is available and cheap, and don't
   downgrade a flag on inference alone when a five-minute direct check would
   settle it.
2. **The review disappearing at the end of the conversation.** Per
   `workspace/legal/SOUL.md` §Auditability: *"All compliance notes, memos,
   and opinions are logged and bus-threaded. If it isn't on the bus, it
   didn't happen."* A review that exists only as chat output does not count
   as Legal having reviewed anything, by this project's own stated standard.

## The artifact

Every review produces a file at
`workspace/legal/compliance_notes/<date>_<platform-or-topic>.md`, built from
`workspace/legal/compliance_note_template.md` (create the template first if
it doesn't exist yet — `workspace/legal/GOALS.md` commits to one existing,
but check, don't assume). Fill every section; an empty field reads as "not
reviewed," not "not applicable" — write "not applicable: `<reason>`"
explicitly if a section genuinely doesn't apply.

Required fields: stream, owner division, reviewer (`legal.compliance` /
Tessa Lin — this is her role even though *you* are the one writing it),
date, source document + how its currency was verified, jurisdictions
reviewed, platforms reviewed, IP/licensing status, privacy considerations,
outstanding flags (ranked by severity, each with a concrete recommended
action — not just "this might be a problem"), and Naomi's sign-off field.

**Naomi's sign-off is a distinct step from Tessa's findings.** Tessa's role
(`legal.compliance`) is `advisory_only` per her own boundaries in
`workspace/legal/PROJECT.yaml` — she doesn't issue rulings. When writing the
note, keep the findings section factual ("§3.1 prohibits X") separate from
the sign-off section's recommendation ("approved with condition: Y"). This
mirrors how the org actually works and keeps the note honest about what's
established fact versus what's a judgment call — useful even though both
personas are being written by the same session in practice.

## Writing the findings

For each clause worth flagging:

- Quote or cite the specific section, don't paraphrase from memory.
- State the concrete failure scenario, not just "this could be a problem" —
  what would actually go wrong, under what conditions.
- Give it a severity (HIGH/MEDIUM/LOW) and a recommended next action.
- If your first read suggests a severity based on the text alone, and a
  cheap way exists to check the *actual* configured state (an app dashboard,
  a database query, a running service's config), do that check before
  finalizing severity — see the three-pass example above. A LOW/MEDIUM/HIGH
  rating chosen from text alone, when direct evidence was available and
  unchecked, is a worse note than one that took the extra step.
- Distinguish "the platform prohibits this in general" from "this specific
  automated integration is prohibited" — general restrictions in a ToS are
  often aimed at abuse (scraping, credential proxying, unsanctioned bots),
  not at whatever officially-granted product/scope the integration is
  actually using. Don't assume the broadest reading is the correct one;
  don't assume the narrowest one either. Resolve it with evidence — the
  provider's own docs for the *specific product being used*, then the app's
  own granted-permissions page, in that order of trust.
- Recurring operational costs (a token that expires and needs re-approval, a
  rate limit that caps a scheduled job's throughput) belong in the note even
  when they're not really "legal" risk — they're the kind of thing a
  pre-launch review is supposed to catch before it becomes a silent failure
  three months in. Cross-reference them into whatever build/ops plan governs
  the integration (e.g. a `Known ceilings` section, a hardening-session
  checklist) so the operational mitigation actually gets built, not just
  noted.

## Threading it on the bus

A note isn't done until it's threaded — this is a mechanical step, not
optional polish. Use `system/scripts/bus.py send <file.json>` with a `memo`
type message:

```json
{
  "id": "legal-compliance-<topic>-<epoch>",
  "from": "legal.compliance",
  "to": "<the agent/project whose work this affects>",
  "subject": "Compliance note: <what was reviewed>",
  "body": "<one-paragraph summary: headline finding, sign-off status, path to the full note>",
  "thread": null,
  "type": "memo",
  "ts": "<ISO-8601 timestamp>"
}
```

Both `from` and `to` must be registered agents in `system/manifest.json` —
`bus.py send` validates this and will reject an unregistered id. Address the
memo to whichever agent actually owns the integration being reviewed (the
project's operational agent, e.g. `sales.social`), not to `board` — `board`
is for things that need a human decision beyond what the compliance note
itself already resolves.

**When new evidence changes a finding, send a follow-up memo — don't
silently edit and move on.** Set the follow-up's `thread` field to the
original message's `id` (or a shortened form of it) so the revision reads as
connected to the original, not as an unrelated new event. Edit the note file
itself too (it's the durable record), but the bus thread is what makes the
*history* of the review auditable — a note that quietly changed from
"blocking" to "resolved" with no trace of why is less trustworthy than one
that shows its work.

## Notifying the human

If the review affects something the user is actively doing (about to click
through an OAuth flow, about to launch a product), send them a plain-language
summary via `telegram_send` (`system/scripts/lib/common.sh`) alongside the
bus thread — the bus is the durable org record, Telegram is how a human
actually finds out in time to act on it. Lead with the headline finding and
the concrete action needed from them, not a table of contents of what was
reviewed.

## Quick checklist

1. Does `workspace/legal/compliance_note_template.md` exist? Create it from
   `workspace/legal/GOALS.md`'s field list if not.
2. Write the note under `compliance_notes/`, one file per review.
3. For each flag: cite the clause, state the failure scenario, check direct
   evidence before finalizing severity if a cheap check exists.
4. Naomi's sign-off is a distinct, explicit field — pending/approved/
   approved-with-condition/blocked, not folded into the findings prose.
5. Thread it: `bus.py send`, `type: "memo"`, `from: legal.compliance`.
6. If new evidence arrives later, send a follow-up memo (threaded) and
   update the note — don't silently overwrite.
7. If it affects something the user is doing right now, tell them directly,
   not just via the bus.
