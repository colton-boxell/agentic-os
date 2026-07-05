# Paper Creation Process Record
## AI and the Workforce: Displacement, Augmentation, and the Distribution of Gains
### AI + Society Series — Paper 2 | ARS Pipeline v3.11.1

**Author:** Colton Boxell
**Series:** AI + Society Series
**Pipeline completed:** July 2026
**Final output:** `ai_workforce_FINAL.pdf` (304 KB)

---

## 1. Paper Identity

| Field | Value |
|---|---|
| Title | AI and the Workforce: Displacement, Augmentation, and the Distribution of Gains |
| Series | AI + Society Series — Paper 2 |
| Precursor paper | AI and Organizational Readiness (Paper 1) |
| Discipline | Labour Economics / Organizational Behaviour / Science and Technology Studies |
| Citation format | APA 7.0 |
| Word count (final) | ~5,800 words |
| Evidence base | 29 peer-reviewed and institutional sources |
| Output format | PDF (WeasyPrint pipeline) |
| Target audience | Technology and operations leaders; practitioner-academic bridge |

---

## 2. Pipeline Stage History

### Stage 1 — RESEARCH
**Mode:** Narrative synthesis from established literature corpus.

The evidence base was assembled around the paper's three causal mechanisms:
- **M1 (implementation design):** Substitution vs. augmentation as a pre-deployment organizational choice
- **M2 (transition architecture):** Reskilling investment downstream of M1
- **M3 (worker leverage):** Empirically anchored by Brynjolfsson, Li & Raymond (2023) call-centre study

Core anchors confirmed: Dell'Acqua et al. (2023) jagged frontier; Brynjolfsson et al. (2021) J-curve; Acemoglu & Restrepo (2022) so-so automation; Autor (2022) middle-skill wage stagnation; OECD (2023) occupation-level AI exposure. Minimum 25-source threshold exceeded (29 sources, v2).

**Human decisions:** Low-skill worker voice dropped from scope — financing constraints make augmentation investment inaccessible at that tier. Middle-skill anchor set to logistics (cognitive-layer displacement risk) and skilled trades/HVAC (physical-execution floor).

---

### Stage 2 — WRITE (Draft v1)
**Mode:** Full academic paper (`academic-paper full`).

Chapter Plan v2.0 produced: 7 chapters, 5,800-word target.

| Chapter | Title | Function |
|---|---|---|
| 1 | Introduction | Paradox, methodology, thesis, ethical frame |
| 2 | The Distributional Paradox | 4-quadrant framework; empirical foundation |
| 3 | Middle-Skill Workers in the Quadrant | Logistics + trades; frontier-adjacency risk |
| 4 | Implementation Design as Distributional Lever | Core chapter; routing frame |
| 5 | Outcomes Across the Quadrant | Q1–Q4 outcomes; M3 empirical anchor |
| 6 | Diagnostic Framework | 3-question diagnostic |
| 7 | Conclusion | Synthesis; ethical restatement; call to action |

**Core thesis (v1):** Implementation design is the primary distributional lever determining who captures AI productivity gains.

**Human decisions:** Utilitarian ethical frame selected (optimal mix of substitution/augmentation → maximum welfare → steady-state harmony). Chapters 5 and 6 consolidated from the original 8-chapter plan. Q1–Q4 structure repeating across all analytical chapters established as the organizing spine.

---

### Stage 2.5 — INTEGRITY CHECK (Pre-Review)
**Result:** PASS

All citations verified against published sources. No fabricated references. Statistical figures confirmed against source documents: Dell'Acqua et al. (2023) +40%/−19% aggregate cluster values; Brynjolfsson, Li & Raymond (2023) 14% productivity gain; Brynjolfsson et al. (2021) 2–3× long-run complementarity gains; Peng et al. (2023) 55.8% speed gain; Noy & Zhang (2023) 18% quality gain.

---

### Stage 3 — REVIEW (Full Panel, 5 Reviewers)
**Decision:** MAJOR REVISION

Panel: Editor-in-Chief (labour economics journal); Methodology Reviewer; Domain Reviewer (labour economics/STS); Perspective Reviewer (organizational behaviour/ethics); Devil's Advocate.

**10-item revision roadmap issued.** Key issues by reviewer:

| Issue | Reviewer | Classification |
|---|---|---|
| Primary lever comparative claim lacks empirical grounding | DA | CRITICAL → resolved as MAJOR (arbitrated) |
| M3 single-sector anchor (call centre only) | Methodology | MAJOR |
| Adjacency not operationalized | Domain | MAJOR |
| Bounded rationality missing from org decision-making | Domain | MAJOR |
| QnA/QnB audience ambiguity | EIC | MAJOR |
| Power/governance framing inadequate | Perspective | MAJOR |
| Low-skill worker voice absent | Perspective | MINOR |
| Institutional isomorphism absent | Domain | MAJOR |
| Labour market sociology scope | EIC | MINOR (deferred) |
| Algorithm deployment how-to | Perspective | MINOR (deferred) |

**Human decisions at Stage 3:**

- **DA-C1 (primary lever claim):** Reviewer disagreement arbitrated. DA required comparative grounding; EIC, Domain, and Methodology found the practitioner-academic synthesis register did not require it. Resolution: Option B — reframe as "practitioner-accessible gateway lever: the organizational decision that determines whether augmentation investment reaches its J-curve inflection point." No comparative argument required; reader infers from their specific context.

- **Labour market sociology (RR1 deferred):** Topic enriched and added to `FUTURE_TOPICS.md` as Paper TBD in series. Alberta-specific chapter-by-chapter framing documented: individual worker exit, informal resistance, professional associations, worker-directed technology assessment.

- **M3 single-sector (RR2 deferred):** Addressed in-paper with explicit structural qualification — call centre is cognitively specific (monitored, knowledge-transfer AI). Logistics and HVAC M3 remain inferred pending data-generation capacity. Full investigation added to `FUTURE_TOPICS.md` under Organizational Readiness binding constraint.

- **Power/governance, labour agent additions:** Option A selected — acknowledge and bound in Ch5, without expanding the paper's scope.

- **Algorithm deployment how-to:** Flagged as future digital product. Forward hook placed in Ch6 conclusion directing readers toward companion resource.

- **Narrative structure:** Revised from Q1/Q2/Q3/Q4 chapter-by-chapter to **QnA (employee perspective) / QnB (employer frame)** dual-voice subsections in Chapters 2–5.

---

### Stage 4 — REVISE (Draft v2)
**Output:** `ai_workforce_draft_v2.md`

All 10 roadmap items addressed. Key structural changes from v1 to v2:

**1. Thesis reframe (DA-C1)**
> v1: "Implementation design is the primary distributional lever..."
> v2: "Implementation design is the practitioner-accessible gateway lever: the organizational decision that determines whether augmentation investment reaches its J-curve inflection point, and whether productivity gains distribute beyond the capital that deployed them."

**2. Adjacency operationalization**
Adjacency defined from Dell'Acqua et al. (2023) jagged frontier boundary condition — tasks approaching Y=0 from below, where inside/outside classification determines Q3 harm vs. Q4 leverage. Definition introduced in Chapter 2 at quadrant framework, with reference to Figure 1.

**3. Figure 1 — The Jagged AI Frontier**
Decision record: adjacency derives from the frontier boundary, not a conceptual placeholder. Three data structure options evaluated:
- Option 1: Task-category binary (inside/outside)
- Option 2: Cognitive-difficulty proxy
- Option 3: Performance impact binary (Dell'Acqua et al. aggregate cluster values)

**Human decision:** Option 3 — performance impact binary, most practitioner-relevant metric with clearest path forward.

Figure implementation: matplotlib (hermes venv); red/black/blue palette (user-directed change from red/grey/tan); inside tasks (blue circles, Y=+0.40), outside tasks (red circles, Y=−0.19), jagged frontier (red polyline, illustrative), naïve smooth frontier (black dashed), adjacency band (light blue shading, Y=−0.15 to 0), logistics/HVAC (blue diamonds, explicitly marked inferred, not Dell'Acqua data).

Data honesty: all caption limitations declared; per-task scores not available from published paper; frontier polyline explicitly illustrative; logistics and HVAC positions are structural inferences.

**Human decision (theoretical framework):** User proposed Newtonian mechanics formalization — adjacency as field gradient (F=dp/dt; E=−∇V). Agreed it was suited for academic theory paper, overly heavy for practitioner-academic synthesis. Added to `FUTURE_TOPICS.md` as standalone theory contribution.

**4. Bounded rationality + institutional isomorphism (Ch4)**
March & Simon (1958) bounded rationality: organizations satisfice, favouring measurable short-horizon substitution ROI over diffuse long-horizon augmentation ROI.
DiMaggio & Powell (1983) institutional isomorphism: mimetic isomorphism explains substitution frame propagation across sectors. Alberta framing added — conservative institutional field, oil-and-gas capital discipline.

**5. QnA/QnB narrative structure**
`### The Worker's Position` and `### The Organizational Frame` subsections added to Chapters 2–5. Holds tension between worker adjacency hope and organizational decision guidance without forcing single-audience choice.

**6. Workers/professional associations (Ch5)**
Added under Option A scope: trade unions, professional associations, and collective bargaining as latent Q4 enablers. Alberta non-unionized context qualified.

---

### Stage 3' — RE-REVIEW (Verification)
**Decision:** ACCEPT WITH MINOR REVISION

All 10 roadmap items resolved. R&R traceability matrix: 10/10 verified.

Minor residuals addressed in-session:
- Unit of analysis bridge: explicit statement added to Ch1 clarifying organizational → worker translation
- Genre declaration: "practitioner-academic synthesis" declared in Ch1 to anchor DA-C1 reframe
- M3 qualification: body-text note in Ch3/Ch4 marking logistics/trades M3 as structurally inferred

---

### Stage 4.5 — FINAL INTEGRITY
**Result:** PASS — zero blocking issues

Citations reverified. No fabricated sources. Statistical figures consistent with source documents. Stop-slop audit triggered at this stage.

---

### Stage 5 — FINALIZE

**Step 1 — Stop-Slop Audit**
Initial score: 31/50 (below 35 threshold). Applied ~20 targeted edits:
- Removed em dashes (13 instances) → rewritten as sentence-level constructions
- Removed binary contrasts ("not X, it's Y") → replaced with direct positive statements
- Removed pull-quote endings in Ch4 and Ch7 → replaced with varied closing structures
- Corrected passive voice on thesis-level sentences → active human-subject constructions
- Removed throat-clearing openers → cut to point

Final score: 41/50. Threshold cleared.

**Step 2 — Content JSON Build**
`tools/build_content_json.py` written and executed. Converts `ai_workforce_draft_v2.md` to `ai_workforce_content.json`:
- Figure 1 markdown block → HTML `<figure>` with `file:///` absolute path (WeasyPrint requirement)
- INSIGHT callouts → styled `<div class="callout">` blocks
- References section → structured list
- Limitations section → methodology field
- Introduction HTML → executive summary extraction
- 7 fixed key takeaways hardcoded

Output: 42,634 chars body, 25 references in structured list.

**Step 3 — PDF Render**
`tools/render_pdf.py product/ai_workforce_content.json product/ai_workforce_FINAL.pdf`
Output: `ai_workforce_FINAL.pdf` — 304 KB.

---

## 3. FUTURE_TOPICS.md — Deferred Topics Register

Five topics deferred from Paper 2 for future development:

| # | Topic | Type | Priority |
|---|---|---|---|
| 1 | Labour market sociology and employment relations (Alberta chapter-by-chapter) | AI + Society Series paper | High |
| 2 | M3 evidence generation — Organizational Readiness binding constraint (data acquisition) | Empirical paper | High |
| 3 | Algorithmic deployment how-to — practitioner guide / digital product | Revenue product | Medium |
| 4 | Jagged frontier visualization | Completed in Paper 2 | Done |
| 5 | Formal theory — adjacency as field gradient (F=dp/dt / E=−∇V) | Academic theory paper | Low |

---

## 4. Human-AI Collaboration Record

### Decision Points Requiring Human Input

| Stage | Decision | Option Chosen | Rationale |
|---|---|---|---|
| Stage 1 | Drop low-skill voice | Yes | Financing constraints make augmentation investment inaccessible at that tier |
| Stage 3 | DA-C1 primary lever reframe | Option B | Practitioner-academic synthesis register does not require comparative argument; reader infers from context |
| Stage 3 | Labour market sociology | Defer to FUTURE_TOPICS | Full paper required; Alberta chapter-by-chapter framing documented |
| Stage 3 | M3 single-sector | Qualify in-paper + defer | Call centre is structurally specific; logistics/trades M3 requires organizational data generation capacity |
| Stage 3 | Power/governance additions | Option A (acknowledge and bound) | Scope discipline; Paper 2 is a framework paper, not a sociology paper |
| Stage 3 | Narrative structure | QnA/QnB dual-voice | Holds employer and worker perspectives without forcing single-audience choice |
| Stage 4 | Adjacency data structure | Option 3 (performance impact binary) | Most practitioner-relevant; clearest path forward; cleanest derivation from Dell'Acqua et al. |
| Stage 4 | Figure colour scheme | Red/black/blue | User preference; replaces red/grey/tan from initial generation |
| Stage 4 | Theoretical framework (F=dp/dt) | Defer to FUTURE_TOPICS | Suited for academic theory paper; overly heavy for this register |

### Human Inputs That Shaped the Paper

1. **Ethical frame:** User oriented the paper toward utilitarian "steady-state harmony" rather than advocacy or prescription. This frame allows the paper to serve both worker and organizational audiences without taking sides on contested distributional questions.

2. **Alberta framing:** User directed specific citation of Alberta's oil-and-gas institutional field and conservative capital-discipline environment. This grounds the institutional isomorphism argument in the paper's primary market context.

3. **J-curve inflection language:** The phrase "whether augmentation investment reaches its J-curve inflection point" was the user's framing, integrated verbatim into the revised thesis sentence. It resolves the DA-C1 tension by making the lever's function mechanistically precise.

4. **Jagged frontier honesty:** User pushed back on conceptual placeholder treatment and required Figure 1 to derive adjacency directly from the Dell'Acqua et al. boundary condition. This decision materially strengthened the paper's empirical grounding.

5. **Series positioning:** User consistently oriented deferred topics toward other papers in the AI + Society Series rather than appending scope to Paper 2. This maintained the paper's register and word count discipline.

---

## 5. Pipeline Tool Record

| Tool | Version | Role |
|---|---|---|
| ARS Academic Pipeline | v3.11.1 | 10-stage orchestration |
| academic-paper | v3.2.0 | Writing and revision |
| academic-paper-reviewer | v1.10.0 | Review and re-review |
| stop-slop | current | Prose quality audit |
| WeasyPrint | current | PDF rendering |
| matplotlib | 3.11.0 | Figure generation |
| markdown | 3.10.2 | MD-to-HTML conversion |
| Python | 3.x (hermes venv) | Script execution |
| Model | claude-sonnet-4-6 | Inference layer |

---

## 6. File Manifest

| File | Description |
|---|---|
| `product/ai_workforce_draft_v2.md` | Final revised manuscript (~5,800 words) |
| `product/ai_workforce_content.json` | WeasyPrint input (42,634 chars body, 25 refs) |
| `product/ai_workforce_FINAL.pdf` | Final PDF deliverable (304 KB) |
| `product/research_state_workforce_paper.md` | Pipeline state file |
| `figures/fig1_jagged_frontier.png` | Figure 1 — 150 DPI PNG |
| `tools/jagged_frontier_fig.py` | Figure generator (matplotlib) |
| `tools/build_content_json.py` | Content JSON builder |
| `tools/render_pdf.py` | WeasyPrint PDF renderer |
| `FUTURE_TOPICS.md` | Deferred topics register (5 entries) |
| `product/ai_workforce_process_summary.md` | This document |
| `product/ai_workforce_process_summary.pdf` | This document (rendered PDF) |

---

*AI + Society Series — Paper 2 pipeline complete. July 2026.*
