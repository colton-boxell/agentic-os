# research_synthesis — TODO

*Last updated: 2026-06-14 | Storefront LIVE*

---

## Immediate (Launch Day)

- [x] WeasyPrint PDF pipeline built
- [x] "Organizational Readiness for AI" — branded PDF rendered
- [x] Payhip storefront live, $27 USD
- [x] Payhip product description (approved copy in `product/payhip_listing_copy_APPROVED.md`)
- [x] Payhip About Me (in `product/payhip_about_me.md`)
- [x] LinkedIn About Me drafted (in `marketing/social_media/drafts/linkedin_about_me.md`)
- [x] Launch post + 3 follow-up posts drafted (in `marketing/social_media/drafts/`)
- [ ] **Update LinkedIn About section** — paste from `drafts/linkedin_about_me.md`
- [ ] **Update LinkedIn headline:**
  ```
  BSc Engineering Physics | Electrician → Red Seal Jan 2027 | I synthesize peer-reviewed AI research for professionals | AI + Society Series
  ```
- [ ] **Enable LinkedIn Creator Mode** (free — no Premium required)
- [ ] **Set LinkedIn Featured section** to Payhip product page (free)
- [ ] **Publish `post_01_launch.md`** — link goes in first comment
- [ ] **Record baseline** follower and connection counts at first post

---

## Near-Term

- [ ] Set up Buffer account and connect LinkedIn profile
- [ ] Configure posting schedule: 1x/week, Tuesday–Thursday 7–9am MT
- [ ] Build LinkedIn banner in Canva (1584×396px) — Tarrytown Green bg, Swiss Coffee text, Oak accent
- [ ] Configure LinkedIn topic tags: Artificial Intelligence, Technology, Business Strategy

---

## Payhip Automation — Explore & Prioritize

**Status:** Open
**Owner:** Dana Kowalski (Operations)
**Trigger:** Revisit at Month 3 check-in (2026-09-08) or at first sale — whichever comes first.

### Questions to Answer

1. **Does Payhip have a public API or webhook system?**
   - What events are available? (sale, refund, new subscriber)
   - Is authentication token-based or OAuth?
   - Rate limits and tier restrictions (free vs paid plan)?

2. **Sale notification pipeline**
   - Can a sale event trigger a Telegram notification to the owner?
   - Proposed path: Payhip webhook → lightweight listener → Telegram bot message
   - Evaluate: worth the maintenance surface at low sales volume?

3. **Financial log automation**
   - Can Marcus Reid's financial snapshot be auto-updated on each sale?
   - Target: append sale date, gross, net (after 5% fee) to a running ledger file
   - Threshold: only worth building after ~10 sales/month

4. **Customer list handling**
   - Payhip collects buyer emails — what does it expose?
   - Policy question: does the owner want to contact buyers directly, or let Payhip handle delivery only?
   - Constraint: no PII storage in project files (SOUL.md)

5. **Discount code generation**
   - Can discount codes be generated programmatically for LinkedIn follower campaigns?
   - Evaluate: manual via Payhip dashboard vs API

6. **Bundle / upsell automation**
   - As catalogue grows (report 2, report 3), can Payhip bundle products automatically?
   - When does a "series bundle" make sense?

### Recommended First Step

Dana to audit Payhip's developer documentation and report back:
- What's available on the free tier
- What requires the $29/month paid tier
- Top 2 automation candidates ranked by ROI vs build cost

---

## Month 3 Check-In (2026-09-08)

- [ ] Review sales data — any traction?
- [ ] Assess posting cadence — sustainable at 1x/week?
- [ ] Payhip automation decision — build or defer?
- [ ] Upgrade Buffer if scheduling needs have grown
- [ ] Colton confirms 4th-year hour accumulation pace (Red Seal Jan 2027 on track?)
