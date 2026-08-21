# Compliance Note — Template

Reusable template per `workspace/legal/GOALS.md`. Copy into
`compliance_notes/<date>_<platform-or-topic>.md`, fill every field. A note
with an empty field is incomplete, not "N/A by default" — write "not
applicable: <reason>" explicitly if a section truly doesn't apply.

---

**Stream:** <canonical stream id from GOAL.md, e.g. `products`>
**Owner division:** <division running the stream, e.g. `sales`>
**Reviewed by:** legal.compliance (Tessa Lin)
**Date:** <YYYY-MM-DD>
**Source document reviewed:** <title, version/date, URL if external>

## Regulatory jurisdictions reviewed

<Which jurisdictions' law was considered — e.g. platform ToS choice-of-law
clause, data protection regime if Personal Information is processed, consumer
protection if selling to end users.>

## ToS platforms reviewed

<Every third-party platform whose terms this note covers.>

## IP / licensing status

<Ownership of the content/product being shipped; any licensed inputs;
AI-disclosure obligations if the product is AI-assisted.>

## Privacy considerations

<What personal data is touched, whose, under what legal basis, where it's
stored, retention/deletion obligations.>

## Outstanding flags

<Every clause or risk that needs a decision from Naomi Reyes (legal.counsel)
or the Board before the stream proceeds. Rank by severity. A note with no
flags should say so explicitly — silence reads as "not reviewed," not
"nothing found.">

## Naomi's sign-off

<Status: pending / approved / approved with conditions / blocked. Empty
until legal.counsel actually signs — Tessa Lin's boundaries are advisory
only and do not include final sign-off.>

---

*Per `workspace/legal/SOUL.md` §Auditability: this note must also be posted
as a `memo`-type message on the internal bus. A note that isn't bus-threaded
did not happen, per policy.*
