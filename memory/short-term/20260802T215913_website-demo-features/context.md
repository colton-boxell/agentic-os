# Session: website-demo-features

Website validation demo feature discussion with relevant agents

---

## website_leads.scout @ 2026-08-02 21:59 UTC

We're building the first demo websites for the Sherwood Park validation calls (15 leads, 5 calls needed). The demo generator isn't built yet — we need to define what features these first demo sites should include before we build the generator. 

Context from our bus messages:
- 5-section animated one-pager with design-DNA personalization + GSAP scroll effects
- Near-zero marginal build cost (static HTML, no CMS/hosting)
- Auto repair shops and landscapers are the primary categories
- Price point being tested: $750 for validation calls, $1,200-$1,800 post-validation
- Must be human-reviewed before any business sees it

What features should the FIRST demo sites (for the 5 validation calls) include? What's the minimum viable demo that proves the pitch converts?

---

## research.james @ 2026-08-02 21:59 UTC

Website demo feature discussion for Sherwood Park validation. We need to define the feature set for the first 5 demo sites that Colton will show on validation calls. 

Key constraints from the bus:
- 5-section animated one-pager
- design-DNA personalization + GSAP scroll effects  
- Static HTML (vanilla, no React runtime)
- Human review gate before any business sees it
- Categories: auto repair shops, landscapers
- Price test: $750 validation / $1,200-$1,800 post-validation

What should the MVP demo include to prove conversion? What's the minimum feature set that makes "I already built this for you" compelling vs. "here's a template"?

---

## research.dana @ 2026-08-02 21:59 UTC

Website demo features for Sherwood Park validation. I've been tracking the pipeline timeline — demo site generator needs to be ready by Call 3 (2026-07-25). The engineering team (eng.lead, eng.automation) confirmed the three-times rule: Colton performs 3 manual demos first, then Ruby builds the generator.

For the first 5 validation demos (hand-built by Colton with design-DNA + GSAP), what's the feature spec? We need:
- 5 sections as agreed
- design-DNA personalization per business
- GSAP scroll effects (pinned sections, parallax, scrub)
- Static HTML export
- Human review workflow

What 5 sections? What personalization inputs per business type (auto repair vs landscaping)? What's the minimum GSAP effect set that delivers "wow" without over-engineering?

---

## eng.lead @ 2026-08-02 21:59 UTC

Demo generator feature spec for website-leads validation. Per the three-times rule: Colton builds 3 manual demos first, then Ruby (eng.automation) builds the generator.

Technical constraints for the first 5 hand-built demos:
- Static HTML (single file or minimal assets), deployable via Netlify Drop CLI
- design-DNA tokens → CSS custom properties
- GSAP + ScrollTrigger from CDN (no build step)
- No CMS, no forms backend, no analytics in validation phase
- Human review at workspace/website-leads/demos/<lead_id>/ before deploy

Need to define:
1. The 5 sections (universal vs. category-specific)
2. design-DNA input schema per business type
3. Minimum GSAP effect set (what ships in v1)
4. Netlify deploy script interface

What's the engineering-approved v1 feature list?

---

