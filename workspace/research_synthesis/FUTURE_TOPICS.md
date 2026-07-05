# AI + Society Series — Future Topics

Topics deferred from Paper 2 (AI and the Workforce) for development in subsequent papers or digital products.

---

## 5. Formal Theory — Adjacency as a Field Gradient Derived from the Frontier Boundary (Academic Paper, AI + Society Series)

**Origin:** Paper 2 Stage 4 revision session — user proposed during jagged frontier figure discussion.

**Core idea:** The relationship between the jagged frontier and worker adjacency risk can be formalized as a field-gradient problem analogous to classical physics:

- **Newtonian mechanics analogy:** The frontier advances with "momentum" p through task-space. The displacement force on workers at a given position is F = dp/dt — proportional to the *rate of frontier advance* through adjacent task territory, not the frontier's absolute position. Workers feel greater risk during rapid frontier advance than during stable periods, even at identical proximity.

- **Poisson/electrostatics analogy:** If V(x, t) is the AI capability potential field over task-type space x and time t, then the displacement pressure on workers at position x is E(x, t) = −∇V(x, t) — the negative gradient of the potential field. Workers in the adjacency band sit at the steepest part of the potential gradient: they are the high-E region. Workers far outside the frontier (e.g., physical/relational tasks) sit in a low-gradient plateau where frontier advance exerts minimal immediate pressure. The jagged frontier boundary is the irregular equipotential surface V(x, t) = V_threshold.

**Why it matters:** This formalization would make adjacency a *derived quantity* — not a threshold declaration but a calculation from the frontier's geometry and rate of advance. It would enable:
- Quantitative adjacency risk estimation from task-exposure time-series data
- Differentiation between "high adjacency risk" (steep gradient, rapid advance) and "nominal adjacency" (shallow gradient, slow advance)
- Predictive modelling of when specific task categories will cross the frontier

**Why deferred:** Overly heavy for the practitioner-academic synthesis register of Paper 2. The formalization requires its own paper with a more specialized mathematical audience. Best suited as an academic theory contribution for a journal like *Journal of Artificial Intelligence Research* or a labour economics theory venue.

**Next step:** Develop as a standalone theory paper or as an appendix to the empirical M3 paper (Future Topic 2). Requires a time-series dataset of task-level AI capability measurements to test the gradient formalization empirically.

---

## 1. Labour Market Sociology and Employment Relations (AI + Society Series — Paper TBD)

**Origin:** Review 1 (EIC) + Review 4 (Perspective), Paper 2 Stage 3 review.

**Scope:** The sociology of work, employment relations, and collective labour agency in AI deployment contexts. Paper 2 treats workers as occupants of quadrant positions; this follow-up examines workers as agents who shape which quadrant they occupy.

**Core questions:**
- How do varieties of capitalism (Hall & Soskice, 2001) shape substitution/augmentation defaults across national and provincial institutional contexts?
- What mechanisms do workers use to contest substitution-oriented deployments and advocate for augmentation paths?
- How do collective institutions (unions, works councils, professional associations) function as M3 activation mechanisms?

**Alberta-specific framing (chapter-by-chapter address):**

| Chapter | Alberta Focus |
|---|---|
| Ch2 (Framework) | Alberta's oil-and-gas economy creates a conservative institutional field with strong mimetic isomorphism — organizations adopt substitution frames because energy-sector peers do. Quadrant assignment is shaped by this field before any individual design choice is made. |
| Ch3 (Middle-Skill) | Alberta apprenticeship bodies (Alberta Apprenticeship and Industry Training) and skilled trades associations (ICBA, CLAC) have established precedent for influencing technology adoption terms in the trades. These are latent M3 activation mechanisms not addressed in Paper 2. |
| Ch4 (Implementation Design) | Alberta's resource-sector capital discipline produces strong institutional isomorphism toward measurable-ROI (substitution) framing. Vendors selling to Alberta's logistics and energy-service supply chain market their AI on headcount-reduction ROI. |
| Ch5 (Outcomes) | Collective bargaining as Q4 enabler: in sectors where workers have bargaining standing, surplus flow (diagnostic Question 3) can be made contractually explicit. Alberta's largely non-unionized middle-skill services economy limits this, but professional associations and merit-shop agreements may provide partial mechanisms. |
| Ch6 (Diagnostic) | Worker-directed technology assessment as a potential fourth diagnostic question: "Do workers in affected roles have a structured voice in the deployment design?" This operationalizes the contested-terrain finding of Kellogg et al. (2020). |

**Mechanisms to address:**
- Individual worker exit as a market-based M3 activation mechanism (competitive labour markets only — constrained in monopsony-adjacent Alberta regional markets)
- Informal resistance and workarounds to algorithmic management benchmarking
- Professional association advocacy: skilled trades associations, professional engineers, IT professional bodies
- Worker-directed technology assessment: emerging practice in European co-determination frameworks; nascent in Canadian context

**Estimated scope:** 6,000–8,000 words. Could serve as Paper 4 or 5 in the AI + Society Series, after Organizational Readiness (Paper 1) and Workforce Distribution (Paper 2) establish the framework.

---

## 2. M3 Evidence Generation — Organizational Readiness Binding Constraint (AI + Society Series — Paper TBD)

**Origin:** Review 2 (Methodology) + Devil's Advocate, Paper 2 Stage 3 review.

**Scope:** The M3 mechanism (worker leverage accumulation through AI augmentation) is empirically anchored in a single call-centre study (Brynjolfsson et al., 2023). Generalization to logistics, skilled trades, and other middle-skill sectors requires sector-specific empirical investigation. That investigation requires organizations that have generated longitudinal performance data from augmentation-oriented AI deployments.

**First binding constraint:** Data acquisition capacity. As established in AI and Organizational Readiness (Paper 1 in this series), an organization that cannot generate, structure, and analyze deployment performance data cannot produce the evidence base M3 requires. M3 empirical investigation is downstream of Organizational Readiness.

**Proposed paper:** "AI Augmentation Outcomes in Middle-Skill Sectors"
- Case study methodology (2–3 organizations that have completed the Organizational Readiness framework)
- Focus sectors: logistics coordination and skilled trades (HVAC, electrical, plumbing)
- Primary research question: Does the tacit-knowledge-transfer mechanism documented by Brynjolfsson et al. (2023) generalize across task structures with physical execution layers and contextual judgment requirements?
- Output: Empirical test of M3 generalizability + sector-specific M3 conditions

**Estimated scope:** Empirical research paper, 7,000–9,000 words. Requires organizational partnerships with data access. Best positioned as Paper 3 or Paper 5 in the AI + Society Series after the readiness and workforce papers provide the conceptual foundation.

---

## 3. Algorithmic Deployment How-To — Practitioner Guide / Digital Product

**Origin:** Review 4 (Perspective), Paper 2 Stage 3 review.

**Scope:** Paper 2's diagnostic framework (Ch6 three-question model) surfaces whether an organization is on an augmentation or substitution path. It does not tell the practitioner *how* to execute augmentation-oriented deployment. That is a distinct discipline — role redesign, vendor contract structuring, AI performance metric design, surplus flow mechanisms — that belongs in a practitioner guide rather than an academic paper.

**Format:** Practitioner guide / playbook (not academic paper). Potential digital income product.

**Hook in Paper 2:** Ch6 conclusion includes a forward hook: "The diagnostic surfaces the choice; implementation is a distinct discipline. Operations leaders who identify an augmentation-oriented deployment path can find the implementation architecture in [companion resource]."

**Potential structure:**
1. Reading the diagnostic output — what your answers mean
2. Augmentation-oriented role redesign — task portfolio architecture for Q4
3. Vendor contract structuring — specifying augmentation success metrics vs. cost-reduction metrics
4. AI performance measurement — designing metrics that capture capability expansion, not just throughput
5. Surplus flow mechanisms — how to embed M3 in compensation and career architecture
6. Alberta case studies — sector-specific implementation in logistics, trades, and professional services

---

## 4. Jagged Frontier Visualization (Technical Asset) — COMPLETE

**Origin:** Paper 2 Stage 4 revision session.
**Status:** Implemented in Paper 2 as Figure 1. Embedded in `ai_workforce_FINAL.pdf`.

**Implementation:**
- File: `figures/fig1_jagged_frontier.png` (150 DPI PNG)
- Generator: `tools/jagged_frontier_fig.py` (matplotlib, hermes venv)
- Data basis: Dell'Acqua et al. (2023) inside/outside binary, aggregate cluster values only
- Palette: red (frontier/outside), black (naïve frontier), blue (inside/adjacency)
- Adjacency band: structural interpretation by the authors, declared in caption
- Logistics/HVAC: marked ◆ as structural inferences, not Dell'Acqua data

No further development required for this entry.
