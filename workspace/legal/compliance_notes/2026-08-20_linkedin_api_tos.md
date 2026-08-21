# Compliance Note — LinkedIn API Terms of Use

**Stream:** `products` (The Chinook Brief)
**Owner division:** sales (`workspace/research_synthesis`)
**Reviewed by:** legal.compliance (Tessa Lin)
**Date:** 2026-08-20
**Source document reviewed:** LinkedIn API Terms of Use, "Last revised on December 13th, 2022" (pasted in full by Colton for review; independently confirmed 2026-08-20 as the current live document at https://www.linkedin.com/legal/l/api-terms-of-use — same revision date, no material differences, §3.1's automation-posting clause verified present verbatim). Governs the LinkedIn Developer app being registered for Postiz to publish The Chinook Brief's content pipeline.

This is an advisory compliance flag list per `legal.compliance`'s boundaries
(`advisory_only`) — not a legal opinion, and not a substitute for outside
counsel if the flags below turn out to matter at scale. It exists to put risk
in front of a human before the pipeline goes live, per `workspace/legal/SOUL.md`
§2: "No new cash stream launches without a Legal compliance note in the record."

## Regulatory jurisdictions reviewed

Governing law is jurisdiction-by-residence per §13.1: Ireland law if Colton
or the business entity is in a "Designated Country" (EU/EEA/Switzerland/UK);
otherwise California law, venue in Santa Clara County. Colton is Canada-based
— neither branch applies directly by residence, meaning the **California
branch governs by the "for all others" catch-all** in §13.1. No Canadian
privacy/consumer-protection analysis was performed here; flagged below if it
becomes material.

## ToS platforms reviewed

LinkedIn API Terms of Use only. Postiz's own terms (as the software vendor)
and Payhip's ToS are out of scope for this note — separate review if not
already on file.

## IP / licensing status

Not applicable to this note — this is a distribution-channel ToS, not a
content-licensing agreement. Chinook Brief's own content ownership is
unaffected by connecting a LinkedIn channel; see IP/licensing coverage in
whatever note governs the product PDFs themselves (Payhip listings).

## Privacy considerations

The only "Member" in scope is Colton's own LinkedIn account — this is a
single-operator connection, not a multi-tenant service touching other
Members' data. Under §4.2, Postiz storing the Member Token/OAuth Access
Token is expressly permitted. §4.3 (storing Profile Data) requires "legally
valid consent" — satisfied trivially here since Colton is both the Member
and the party granting consent via the OAuth flow itself. §5.1 requires the
Application to have its own user agreement/privacy policy "readily available
to your Users" — Postiz as shipped software presumably carries this as the
vendor; **not independently verified in this note**. Low materiality at
single-operator scale; becomes a real gap only if this Postiz instance is
ever opened to other users.

## Outstanding flags

**1. RESOLVED, was HIGH — §3.1's "automate posting" restriction does not
apply to the sanctioned `w_member_social` publishing path.** Updated
2026-08-20 after reviewing LinkedIn's own "Share on LinkedIn" self-serve
documentation
(https://learn.microsoft.com/en-ca/linkedin/consumer/integrations/self-serve/share-on-linkedin,
supplied by Colton) against Colton's actual Developer app (id `263314160`).
Findings:
   - The product is added **directly from the Developer Portal's Products
     tab, self-serve, no separate review queue described** — "add the Share
     on LinkedIn product which will grant you `w_member_social`." This
     contradicts the note's earlier assumption of a gated Vetted-Program-only
     grant; it isn't gated that way.
   - LinkedIn **publishes explicit daily rate limits** for this exact
     endpoint (`POST /v2/ugcPosts`): 150 requests/member/day, 100,000/app/day
     (UTC). Publishing a per-day *quota* for an action only makes sense if
     repeated, unattended calls are the expected usage pattern — this is
     affirmative design evidence that programmatic/scheduled posting is the
     product's intended use, not an edge case tolerated despite §3.1.
   - Reading now adopted: §3.1's "automate posting" restriction targets
     unsanctioned automation (scraping-driven or credential-proxying bots
     acting outside any granted product), not calls made through a product a
     developer explicitly requested and was granted. Postiz's own
     established use of this exact pattern (per Session 1's due diligence)
     is corroborating, not just analogous.
   - **Not independently confirmed:** whether `w_member_social` is actually
     showing as *granted* (not just requested) on Colton's app — the
     dashboard URL he supplied (`.../apps/263314160/products/share-on-linkedin/endpoints`)
     requires an authenticated LinkedIn session and could not be fetched by
     this review. **Residual action, LOW effort:** Colton confirm from his
     own logged-in screen that "Share on LinkedIn" shows Verified/Approved
     status (not "Pending") before Session 5's first automated post.

**2. MEDIUM — §1.4.5 Self-Serve eligibility requires the Application "DOES
NOT rely on access to the APIs as a fundamental aspect of your business."**
`GOAL.md`'s own strategy language calls the LinkedIn-routed content pipeline
"the revenue path for the `products` stream" and gate 2 of the sequencing
plan treats one LinkedIn post as a hard milestone. That reads uncomfortably
close to "fundamental." Likely low real-world enforcement risk at this
volume (≤1 post/day, single channel), but worth Naomi/Board awareness rather
than silently assuming Self-Serve tier is the right long-term fit if the
channel count or volume ever grows.

**3. MEDIUM — §11.3: LinkedIn may suspend or terminate API access "at any
time for any reason," with 30 days' notice only in some cases and **none**
in others.** This is a standing single-point-of-failure risk for the
distribution plan, not a defect in how we'd use the API — flagging so it's
a known, accepted risk rather than a surprise. No action needed beyond
awareness; the existing plan's GA4-driven gating (don't over-invest until
distribution is proven) already limits exposure.

**4. LOW — §12.4: Colton indemnifies LinkedIn for claims arising from the
Application; LinkedIn does not reciprocate.** Standard one-way indemnity for
this class of agreement — noted, not actionable.

**5. LOW — §6.1 brand-use restriction**: any Chinook Brief marketing copy
must not imply LinkedIn endorsement or a partnership beyond "integrates with
LinkedIn." Relevant if any future landing-page copy mentions the LinkedIn
connection — flag for whoever writes that copy, not a blocker now.

**No flag on:** advertising use (§1.4.2 — not applicable, no ad targeting
planned), scraping/Non-Official Content (§3.1 — Postiz uses the official
API/OAuth only), credential proxying (§3.1 — OAuth flow only, no
username/password handling), test-profile misuse (§2.3 — not in use).

## Naomi's sign-off

**Approved with condition.** Flag #1 (automated posting under §3.1) is
resolved by direct confirmation: `w_member_social` is granted on app
`263314160`'s Auth tab. Condition on approval: **flag #6 (60-day token
expiry, no silent refresh at this access tier) must have an operational
mitigation in place before Session 5's automated posting is treated as
unattended-safe** — either a dated reminder or an automated pre-expiry alert
routed through the existing Telegram channel. This is an operations item for
`sales.social`/Vera to implement, not a further Legal blocker; Legal's
condition is that *some* mitigation exists, not which one.
**Flag #1 now CLOSED, confirmed by direct evidence, not inference:** Colton
checked the app's **Auth** tab (not the static `/endpoints` reference page
originally linked — that page documents the product generically, it isn't
account-specific) and confirmed `w_member_social` is listed under granted
OAuth 2.0 scopes. The automated-posting path is cleared.

**6. MEDIUM, NEW — access tokens expire every 60 days; no silent refresh at
this access tier.** Colton reports the OAuth token is valid for 2 months, in
line with LinkedIn's documented default. LinkedIn does support programmatic
refresh tokens (60-day access token silently renewed for up to a year), but
**only for approved Marketing Developer Platform (MDP) partners** — a
separate, gated application process, distinct from the self-serve Consumer
tier this app is on. Apps without MDP approval do not receive a
`refresh_token` in the OAuth response at all. Practical effect: **the
LinkedIn connection in Postiz will need a manual re-authentication click
roughly every 60 days, indefinitely**, unless Colton later applies for and
is approved into MDP. This is a recurring operational item, not a one-time
setup step — flagging so it's planned for (a dated reminder / an alert
before expiry) rather than discovered as a silent pipeline failure. See
distribution plan Known Ceilings for the operational mitigation.

---

*Bus-threaded per `workspace/legal/SOUL.md` §Auditability — see
`system/bus/sales.social/inbox/` for the corresponding memo.*
