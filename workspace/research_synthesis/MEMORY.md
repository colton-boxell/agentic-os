# research_synthesis — Project Memory

*Current as of: 2026-06-08. Updated after each significant project event.*

---

## Project Status: Pre-Revenue / Pipeline Definition

The founding counsel session has concluded. The business model is defined, the technical pipeline is proven in prototype, and the MVP can be operational within one weekend of focused work. No sales have been made. No storefront is live. No LinkedIn content has been published.

---

## What We Know

### The Business
- Selling AI-assisted deep research synthesis PDFs on the intersection of AI and society
- Primary distribution channel: LinkedIn organic content funnel
- Target buyer: LinkedIn professionals and business decision-makers who lack time to read academic literature
- Planned price point: $27 per PDF (to be reviewed after 50 sales)
- Year 1 gross revenue target: $15,000 (ambitious; conservative expectation is $2,000–$5,000)
- Year 2 gross revenue target: $15,000 (realistic if funnel builds as planned)

### The Financials
- Operating costs: $60/month fixed + Payhip fees (5% free tier, or $29/month flat above ~$580/month in sales)
- Financial runway: Indefinite — owner has salaried employment as backstop
- Break-even: Trivially low due to near-zero marginal production cost
- Year 1 net (best case): ~$13,530 after fees and operating costs
- Evaluation milestone: Not revenue-based in month 6 — target 500 LinkedIn followers, 1 PDF live, 10 sales

### The Product
- Two prototype PDFs already built and stored at `/opt/data/life/digital_incomes/online_pdfs/`
  - `ai_value_research_report.pdf` — Deep research synthesis: "Generating Real Value with AI and Machine Systems"
  - `ai_organizational_readiness_paper.pdf` — Framework paper: "Maximizing Organizational Readiness for AI Value Realization"
- Both are strong intellectual products packaged as academic outputs; require commercial repackaging (cover, buyer-facing framing, value statement)
- The organizational readiness paper is the stronger immediate commercial product due to its Key Takeaways section
- Dual-version strategy (technical + general audience) is approved but deferred until the single-lane model is proven

### The Marketing
- Platform: LinkedIn personal profile (Creator Mode)
- Funnel: LinkedIn content → Payhip storefront → PDF purchase (no email list intermediary, by owner preference)
- Posting cadence: 1x/week to start, ramp to 3x/week by month 4–5
- LinkedIn link penalty: External links in post body suppress reach 40–60%; use first-comment link strategy
- Audience size at launch: Zero. Audience building is the primary year-1 activity.

### The Pipeline (Defined, Not Yet Built)
```
Topic selected (human)
    ↓
ARS deep-research → research synthesis
    ↓
ARS academic-paper → structured paper
    ↓
Reportlab PDF generator → branded, designed PDF
    ↓
Claude Code → LinkedIn post drafts (3–5 variations)
    ↓
Human review and approval (60-second gate)
    ↓
Buffer → scheduled LinkedIn post
    ↓
Payhip storefront → PDF available for purchase
```

---

## What Is Pending

| Item | Owner | Priority |
|---|---|---|
| ~~Content strategy meeting~~ | ~~Human~~ | **Done 2026-06-14** — see `content_strategy.md` |
| PDF design template build | Dana | High — content strategy complete, can start |
| Commercial repackaging of prototype PDFs | James | High — unblocked by content strategy |
| First 3 LinkedIn posts drafted | Sophia | Can start now |
| LinkedIn post drafting workflow | Dana | Can start now |
| Payhip storefront setup | Human + Dana | High — blocks first sale |
| LinkedIn Creator Mode activation | Human | High — blocks funnel |
| Buffer account setup | Human + Dana | High — blocks scheduling pipeline |

---

## Open Decisions

- Email list: Deferred. Owner preference is direct LinkedIn → storefront funnel. Revisit if storefront conversion is below 1% at month 6.
- Dual-version products: Deferred until single-version model is validated.
- Pricing optimizer agent: Deferred until 50 sales of data exist.
- LinkedIn MCP automation: Not viable for personal profile posting via unofficial API. Pipeline uses Buffer as scheduling layer.

---

## Content Strategy Decisions (2026-06-14)

Full spec at `content_strategy.md`. Key decisions:
- **Voice:** Authoritative & conversational. First-person, opinionated, backed by sources. No hedging.
- **LinkedIn format:** Text-only. Hook → tension → 3–5 insights → CTA. External links in first comment only.
- **PDF design:** Bold & designed. Cover: Tarrytown Green (`#415752`) background, Swiss Coffee (`#EEECE1`) type, Oak (`#D0A67D`) accent bar, "AI + Society Series" brand mark in Brass (`#B5A642`). Interior: Swiss Coffee background, Tarrytown Green body text, Oak section headers, Brass pull quotes/highlights.
- **Brand name:** "AI + Society Series" — intentionally generic to allow expansion to other topic areas (AI + Healthcare, AI + Finance, etc.)
- **AI disclosure:** Page 2 inside cover, plain language, standard block defined in `content_strategy.md`.

## Key Risks on Record

| Risk | Likelihood | Mitigation |
|---|---|---|
| LinkedIn algorithm suppression | Medium | Consistent authentic posting; first-comment link strategy; no ToS violations |
| Slow audience growth (6–9 months near-zero revenue) | High | Owner has salary backstop; set month-6 milestone metrics, not revenue targets |
| Credibility gap (knowledge depth) | Medium | Prototype outputs are already sophisticated; AI disclosure included in all products |
| Platform dependency (LinkedIn changes algorithm or ToS) | Low-Medium | Acceptable risk for now; email list revisit at month 6 |
| Citation fabrication in AI-generated research | Low | Source verification enforced; SOUL.md integrity rules apply to all outputs |
