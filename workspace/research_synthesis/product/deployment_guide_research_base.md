# Research Base — The Algorithmic Deployment Guide
## AI + Society Series — Future Topic 3 (Practitioner Guide, not an academic paper)

*Saved: 2026-08-06 | Status: Research/synthesis phase only (deep-research `lit-review` mode). No guide content drafted. No publication step taken.*

**AI disclosure:** This research base was compiled with AI-assisted web search and synthesis (Claude, Anthropic). All sources below were independently located and their bibliographic details verified against the search results returned; none were fabricated or reconstructed from partial memory. Per project SOUL.md, this disclosure carries forward into any published product built from this material.

---

## Origin & Scope

Paper 2 (*AI and the Workforce*, `ai_workforce_FINAL.pdf`) ends with a diagnostic: a 3-question framework (routing frame? role destination? surplus flow?) that tells an organization whether it is on a substitution or augmentation deployment path. Paper 2 deliberately stops there — Ch6 states the diagnostic surfaces the choice but implementation is "a distinct discipline." This guide is that distinct discipline: a practitioner playbook for organizations that have run the diagnostic, landed on "augmentation," and need to know how to execute it.

**Format:** Not an academic paper. No APA report scaffolding, no formal literature-review chapter. This is the evidence base a playbook draft will be built from — annotated bibliography + synthesis, per deep-research `lit-review` mode.

### Research Question Brief

Four sub-questions, one per proposed guide section (FUTURE_TOPICS.md §3, items 2–5; item 1 "reading the diagnostic output" and item 6 "Alberta case studies" are integrative/framing sections that draw on Paper 2's existing evidence base rather than requiring new literature):

1. **Role redesign** — How do organizations restructure roles and task portfolios to route AI toward complementarity (augmentation) rather than substitution?
2. **Vendor contracts** — How do organizations specify AI procurement/vendor success metrics that reward augmentation outcomes rather than headcount reduction?
3. **Performance measurement** — What metrics capture capability expansion (skill growth, task-portfolio broadening) rather than throughput alone?
4. **Surplus flow** — Through what mechanisms do AI-driven productivity gains reach workers (compensation, career architecture, bargaining), and what happens when they don't?

**Scope boundaries:** In scope — organizational design, HR/compensation, procurement, and management-science literature on human-AI task allocation and gain distribution. Out of scope — technical AI/ML implementation detail, model selection, or infrastructure (this guide is about deployment *design*, not engineering).

**Method note:** Narrative synthesis via targeted web search (WebSearch tool), source-tiered per the deep-research evidence hierarchy. This is a lit-review pass, not a systematic/PRISMA search — breadth sufficient for a practitioner guide's evidentiary claims, not exhaustive.

---

## Annotated Bibliography

Tier labels follow `references/source_quality_hierarchy.md` (deep-research skill): peer-reviewed empirical/experimental work is highest tier; theory papers in top journals are tier-appropriate for conceptual claims; think-tank and practitioner/industry sources are graded lower and flagged as such — used only for illustrative or field-practice claims, never as the sole support for an empirical claim.

### 1. Role redesign / task allocation

**Fügener, A., Grahl, J., Gupta, A., & Ketter, W. (2022). Cognitive challenges in human–artificial intelligence collaboration: Investigating the path toward productive delegation. *Information Systems Research, 33*(2), 678–696.** https://doi.org/10.1287/isre.2021.1079
Peer-reviewed experimental study (Tier — Level III, controlled experiment). Finds human+AI teams outperform AI alone only when the *AI* delegates to humans, not the reverse — humans have poor metaknowledge of their own capability relative to the AI's, and delegate badly. Direct evidence for the guide's role-redesign section: delegation architecture must be designed into the system, not left to worker judgment call-by-call.

**Fügener, A., Walzner, D., & Gupta, A. (2026). Roles of artificial intelligence in collaboration with humans: Automation, augmentation, and the future of work. *Management Science, 72*(1), 538–557.** https://doi.org/10.1287/mnsc.2024.05684
Peer-reviewed theory/formal model (Tier — published in top-tier journal; citation confirmed and updated 2026-08-06, no longer "forthcoming" — full volume/issue/DOI now available, verified against pubsonline.informs.org). Gives the task allocation rule this guide needs: AI automates where *between-task* complementarity is high (task fully replaceable), AI augments where *within-task* complementarity is high (human and AI performance is similar on the same task), and humans work alone where AI performance lags badly. This is a formalizable design rule for Guide §2 (task portfolio architecture).

**Raisch, S., & Krakowski, S. (2021). Artificial intelligence and management: The automation–augmentation paradox. *Academy of Management Review, 46*(1), 192–210.** https://doi.org/10.5465/amr.2018.0072
Peer-reviewed conceptual paper, top management journal (Tier — theory paper, high citation influence). Key caution for the guide: automation and augmentation are not a clean either/or organizational choice — they are interdependent across time, and over-committing to either creates a reinforcing cycle (over-automating erodes the augmentation option; over-augmenting under-captures efficiency). The guide should frame Q4 role redesign as a portfolio balance, not a pure-augmentation mandate — directly relevant, tempers Paper 2's clean quadrant framing.

**Wilson, H. J., & Daugherty, P. R. (2018). Collaborative intelligence: Humans and AI are joining forces. *Harvard Business Review, 96*(4), 114–123.**
Practitioner source backed by a 1,500-company research base (Tier — practitioner/industry, large-N survey, not peer-reviewed). Coins the "missing middle" — the augmentation zone between full automation and unassisted human work — and reports firms operating there see materially better revenue/profitability growth than peers. Useful as the guide's accessible framing device for Q4, but the causal claim (missing-middle work *causes* the growth differential) is correlational and should be presented as such.

### 2. Vendor contract structuring

**Georgia Technology Authority. (2025). *Procurement of AI Tools: Guidelines for Responsible Use* (GS-25-002).** https://gta-psg.georgia.gov/psg/procurement-ai-tools-guidelines-responsible-use-gs-25-002
Government policy/procurement standard (Tier — official governance document, not peer-reviewed but authoritative for procurement practice). Establishes the kind of formal clause structure (disclosure, audit rights, performance monitoring) a public-sector AI contract requires — a template pattern the guide can adapt for private-sector augmentation-outcome clauses.

**Patel, O. (2026). The AI procurement and contracts toolkit: 10 practical resources.** Substack (AI Governance).
Practitioner/gray literature (Tier — lowest, single-author blog, use for illustrative clause language only, not as an empirical claim). Catalogs concrete AI-specific contract clause types now appearing in enterprise deals: named performance-dimension disclosure, incident-reporting windows, buyer verification rights.

**AnyReach. (2026). Enterprise buyers are adding AI clauses to BPO contracts — here's what they say.** Industry blog.
Practitioner/gray literature (Tier — lowest, vendor-adjacent blog; treat claims as directional, not verified statistics). Reports a shift in BPO/outsourcing contracts toward clauses tied to workflow resilience and decision-quality metrics, alongside — not replacing — cost-savings clauses. Consistent directionally with the procurement-KPI search below, but this is the weakest-tier source in the set and should not carry a claim alone.

**Note on this section's evidence base:** no peer-reviewed academic literature was found specifically on AI vendor-contract success-metric design (as distinct from general IT-vendor management literature, which predates the AI-specific augmentation/substitution framing). This is a **genuine evidence gap** — see Synthesis, below.

### 3. Performance measurement — capability expansion vs. throughput

**Brynjolfsson, E., Li, D., & Raymond, L. R. (2023). Generative AI at work.** *Already verified as the M3 empirical anchor in Paper 2* — reused here without re-verification per this guide's directive. Call-center field study: AI-assisted agents saw a 14% productivity gain concentrated among lower-tenure workers, alongside measurable skill-gap narrowing (novice agents' resolution patterns converged toward expert patterns faster with AI assistance). This is the strongest available empirical instance of a metric that captures capability expansion (skill-gap convergence) rather than throughput alone — the guide's §4 (performance measurement design) should build its central worked example around this study rather than around any of the gray-literature "skills uplift" frameworks below.

**"The Iceberg Index: Measuring skills-centered exposure in the AI economy" (2026). arXiv preprint.** https://arxiv.org/pdf/2510.25137
Preprint, not yet peer-reviewed (Tier — Level II-equivalent pending review; treat findings as provisional). Proposes a skills-centered (rather than task- or occupation-centered) measurement framework for AI exposure — methodologically relevant to the guide's argument that measurement granularity (skill-level, not job-level) is what makes capability-expansion tracking possible at all.

**Worklytics. (2026). How to measure employee AI productivity accurately.** Industry blog.
Practitioner/gray literature (Tier — lowest). Useful only as a catalog of what organizations are *attempting* to measure in practice (time savings, strategic-hours reallocation, skills-uplift rate) — not as validated methodology. The guide should present these as candidate metric categories, explicitly caveated as unvalidated against the Brynjolfsson et al. gold-standard example.

**Note on this section's evidence base:** beyond the Brynjolfsson et al. anchor, capability-expansion measurement is dominated by practitioner frameworks with no published validation. This is the guide's second genuine evidence gap.

### 4. Surplus-flow / compensation mechanisms

**Kellogg, K. C., Valentine, M. A., & Christin, A. (2020). Algorithms at work: The new contested terrain of control. *Academy of Management Annals, 14*(1), 366–410.**
Peer-reviewed synthesis, top management journal (Tier — high-quality narrative synthesis of an empirical literature). Documents the "6 Rs" of algorithmic control (restrict, recommend, record, rate, replace, reward) and worker resistance mechanisms ("algoactivism," collective organizing). Directly supports Future Topic 1's labour-sociology framing and this guide's surplus-flow section: surplus does not flow to workers by default, it flows through contested mechanisms that management can choose to enable or suppress. This is the single strongest peer-reviewed source available for the guide's most normatively loaded section.

**Economic Policy Institute. (2026). *The productivity–pay gap*.** https://www.epi.org/productivity-pay-gap/
Think-tank research series with transparent, documented methodology (Tier — non-peer-reviewed but methodologically transparent; a widely cited baseline in labor economics policy discussion, though its framing is contested by some economists — see caveat below). Reports productivity has grown roughly 2.7–3.5× faster than typical-worker pay since 1979. Establishes the guide's baseline claim: absent a deliberate mechanism, productivity gains do not reach workers.
*Caveat — must be disclosed if used:* CEPR and other economists dispute EPI's specific multiplier (deflator and compensation-measure choices are contested). The guide should cite the *direction and structural claim* (a persistent gap exists, worker share has fallen since 1979) rather than the precise multiplier, and should note the methodological dispute rather than presenting EPI's number as an uncontested fact — this is exactly the "contradiction disclosure" the deep-research quality standard requires.

**LegalClarity. (2026). What is gainsharing? Plans, formulas, and legal rules.** Legal explainer.
Practitioner/gray literature (Tier — lowest, but factually checkable against primary law). Confirms gainsharing plans are a mandatory subject of collective bargaining under the NLRA where a union is present — a concrete legal mechanism the guide can point to for unionized-context surplus-flow design.
**Verified 2026-08-06** against the NLRA's mandatory-subjects framework (*NLRB v. Borg-Warner Corp.*, 356 U.S. 342 (1958), the controlling case establishing the mandatory/permissive/illegal categorization) and secondary explainers of that framework (ICSOM, FCA International). "Wages" — including bonuses, profit-sharing, pensions, and other compensation mechanisms — is well-established as a mandatory bargaining subject; gainsharing plans, as a compensation mechanism, fall within that category by the same logic. No NLRB decision or court case specifically naming "gainsharing" was found in this search, so the claim is **accurate but derived by analogy to the settled "wages" category, not confirmed by a gainsharing-specific ruling** — the guide should state it this way (a compensation mechanism falling under mandatory-bargaining "wages," not a gainsharing-specific NLRB holding) rather than citing LegalClarity as if a specific case existed.

**Center for American Progress. (2026). Unions give workers a voice over how AI affects their jobs.** Think-tank/advocacy publication.
Practitioner/gray literature, explicitly advocacy-oriented (Tier — lowest; report claims as the organization's position, not neutral fact). Documents specific union contract clauses (advance notice of AI deployment, joint labor-management AI committees) as an existing, non-hypothetical surplus-flow/voice mechanism — useful as a concrete example for the guide, with the advocacy framing disclosed.

**Dube, A. (2019). Monopsony and employer power.** *Already verified as an anchor in Paper 2* — reused here without re-verification. Establishes that in concentrated local labor markets (a documented feature of the Alberta middle-skill economy per Paper 2 Ch3), individual worker exit is a weak surplus-flow mechanism — relevant to why the guide's Alberta case-study section (§6) should not lean on "workers will just negotiate for their share" as a default assumption.

---

## Synthesis

### Cross-source themes

1. **Surplus does not flow by default; it flows through designed mechanisms.** Every source that touches compensation (EPI, Kellogg et al., Dube 2019, CAP) converges on this: absent an explicit institutional mechanism (bargaining, gainsharing formula, contractual voice clause), productivity gains accrue to the organization, not the worker. This is the strongest, most consistent finding across the bibliography and should be the guide's central claim in §5.

2. **Task-level delegation design, not organizational intent, determines augmentation vs. substitution outcomes.** Fügener et al. (2022, 2026) and Raisch & Krakowski (2021) agree that the automation/augmentation split is a *task-level* engineering and workflow-design choice, made concretely in where the AI is given delegation authority — not a strategy-deck-level commitment. This directly operationalizes Paper 2's M1 (implementation design) for the guide's §2: the practitioner-level unit of design is the individual task boundary, not the role as a whole.

3. **Measurement follows deployment design, not the reverse.** The one rigorous empirical example of capability-expansion measurement (Brynjolfsson et al. 2023) exists *because* the call-center deployment was already augmentation-oriented and instrumented to capture skill-convergence data. The gray-literature "skills uplift" metrics catalogued by Worklytics/ISHIR describe aspiration, not validated practice. The guide should be explicit that §4 (performance measurement) is only executable *after* §2 (role redesign) has been done correctly — measurement cannot retrofit capability tracking onto a deployment that was never instrumented for it.

### Contradictions / disputed claims (both sides reported)

- **EPI's productivity-pay gap multiplier is contested.** EPI reports productivity outpacing typical-worker pay by 2.7–3.5×; CEPR and other economists dispute the specific deflator and compensation-measure choices behind that number, while not disputing the qualitative direction (a real, persistent gap since 1979). The guide should cite the structural claim, not the precise multiplier — see caveat under the EPI entry above.
- **Wilson & Daugherty's "missing middle" growth claim is correlational, not causal**, drawn from a large but self-selected sample of companies already investing in AI collaboration — companies capable of that investment may differ systematically from non-adopters in ways that also predict growth. The guide can use the framing device (missing middle) but should not present the 60%/40% growth figures as a causal return on augmentation design.

### Evidence gaps (constrain what the guide can credibly claim)

1. **No peer-reviewed literature on AI-specific vendor-contract success-metric design exists yet.** §3 (vendor contracts) of the guide will have to be built primarily from practitioner/gray sources (Patel, AnyReach, the Georgia procurement standard) rather than academic evidence. The guide should present §3 as a practitioner synthesis of emerging contract practice, not as an evidence-backed academic claim, and should say so explicitly — consistent with the project's "no misrepresented findings" rule.
2. **No validated methodology exists for measuring capability expansion outside the single Brynjolfsson et al. (2023) call-center case.** §4 has one strong worked example and a set of unvalidated candidate frameworks. The guide should build §4 around adapting the Brynjolfsson methodology (skill-convergence tracking) to other sectors, rather than presenting a general-purpose "capability expansion metric" as already established.
3. **No sector-specific (logistics, skilled trades) empirical evidence was found for any of the four sub-questions.** This mirrors the exact gap Future Topic 2 (M3 Evidence Generation) already identifies as blocked on organizational partnerships. Guide §6 (Alberta case studies) will therefore have to be framed as *structural inference* from the general literature applied to Alberta's institutional context (as Paper 2 Ch3 already does for the diagnostic), not as sector-specific empirical findings — the guide must not imply Alberta-specific data exists where it doesn't.

---

## Implications for Guide Structure

Mapping synthesis findings back to the 6-part structure proposed in `FUTURE_TOPICS.md` Future Topic 3:

| Guide Section | Evidence Support | Note |
|---|---|---|
| 1. Reading the diagnostic output | Strong — draws on Paper 2's own established framework, no new research needed | Integrative section |
| 2. Augmentation-oriented role redesign | Strong — Fügener et al. (2022, 2026), Raisch & Krakowski (2021) give a defensible task-level design rule | Core evidentiary chapter |
| 3. Vendor contract structuring | Weak — gray literature only, no peer-reviewed AI-specific source found | Must be framed as practitioner synthesis, not research finding |
| 4. AI performance measurement | Moderate — one strong empirical anchor (Brynjolfsson et al. 2023), rest is unvalidated practitioner framework | Build around the one worked example; caveat the rest |
| 5. Surplus flow mechanisms | Strong — Kellogg et al. (2020), EPI, Dube (2019), CAP converge; this is the guide's best-supported and most important section | Central claim: surplus flows only through designed mechanisms |
| 6. Alberta case studies | Weak on sector-specific data, same gap as Future Topic 2 | Present as structural inference from general literature + Alberta institutional context (per Paper 2 Ch3), not as sector-specific findings |

**Overall implication:** the guide can be written credibly, but §3 and §6 require explicit "this is practitioner synthesis / structural inference, not established research finding" framing to avoid the kind of misrepresentation SOUL.md prohibits. §2 and §5 are the guide's strongest, most defensible chapters and should carry the most weight in the eventual pitch/marketing framing.

---

## Next Steps

This file is a research base only. No guide content has been drafted, no marketing assets touched, nothing published. Recommended next step: human review of this research base (particularly the two flagged evidence gaps and the EPI/Wilson-Daugherty caveats), then proceed to outline/drafting under whichever ARS mode (or manual drafting) the owner prefers for a non-academic practitioner-guide format — `academic-paper` in its default APA mode does not fit this product; drafting will need to depart from that template.
