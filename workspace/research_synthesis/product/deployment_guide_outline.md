# Outline — The Algorithmic Deployment Guide
## AI + Society Series — Future Topic 3 (Practitioner Guide)

*Saved: 2026-08-06 | Status: Outline only — no chapter prose drafted, nothing published.*

**AI disclosure:** Drafted with AI assistance (Claude, Anthropic), built directly from `deployment_guide_research_base.md`. Carries forward per project SOUL.md.

---

## Identity

| Field | Value |
|---|---|
| Title (working) | The Algorithmic Deployment Guide: Executing the Augmentation Path |
| Series | AI + Society Series — companion to Paper 2 (*AI and the Workforce*) |
| Type | Practitioner guide / playbook — **not** an academic paper, no APA scaffolding |
| Discipline register | Same as Paper 2: operations/technology leaders, plain-English, first-person, opinionated-but-sourced (per `content_strategy.md` voice rules) |
| Precursor | `ai_workforce_FINAL.pdf` (Paper 2) — Ch6's 3-question diagnostic is this guide's entry point |
| Target length | 3,500–4,500 words. Shorter than Paper 2: this is execution detail, not a new evidence-building argument, and two of six sections (§3, §6) can't sustain academic-paper depth honestly. |
| Evidence posture | Mixed-tier by design — §2/§5 are evidence-led, §3/§6 are explicitly practitioner-synthesis/structural-inference (see below). This must be visible to the reader, not smoothed over. |

---

## Framing decision carried from the research base

Two of six sections rest on thin or zero peer-reviewed evidence (§3 vendor contracts: zero peer-reviewed sources; §6 Alberta case studies: zero sector-specific data). Per SOUL.md ("research outputs must not misrepresent... research integrity is non-negotiable"), the guide handles this with a **labeled register shift** rather than silent smoothing: strong sections state findings, weak sections state "the pattern practitioners are converging on" or "structural inference from the general literature applied to Alberta's institutional context" — same device Paper 2 Ch3 already used for Alberta framing. A short **"How to read this guide"** note in the intro sets this expectation once, so it doesn't need re-flagging in every section header.

---

## Chapter Plan

| § | Title | Words | Evidence posture | Key sources |
|---|---|---|---|---|
| 0 | How to Read This Guide | 200 | Framing note | — |
| 1 | Reading Your Diagnostic Output | 500 | Strong (Paper 2 reuse) | Paper 2 Ch6 3-question diagnostic, 4-quadrant framework |
| 2 | Role Redesign: Where the AI Gets Delegation Authority | 900 | Strong | Fügener et al. (2022, 2026); Raisch & Krakowski (2021); Wilson & Daugherty (2018) |
| 3 | Vendor Contracts: Buying Augmentation, Not Headcount Reduction | 600 | Weak — labeled practitioner synthesis | Georgia GTA procurement standard; Patel (2026); AnyReach (2026) |
| 4 | Measuring What Matters: Capability Expansion vs. Throughput | 700 | Moderate — one strong anchor | Brynjolfsson, Li & Raymond (2023); Iceberg Index preprint (caveated); Worklytics (caveated) |
| 5 | Where the Surplus Goes: Compensation and Bargaining Design | 900 | Strong — best-supported chapter | Kellogg, Valentine & Christin (2020); EPI (caveated multiplier); Dube (2019); CAP; LegalClarity (verified 2026-08-06 — see below) |
| 6 | Alberta in Practice: Logistics and the Trades | 500 | Weak — labeled structural inference | Paper 2 Ch3 institutional framing; no new sector data |
| 7 | Closing: The Diagnostic Was the Easy Part | 300 | Synthesis | — |
| **Total** | | **~4,600** | | |

---

### §0 — How to Read This Guide (~200w)
- One-time framing note: this guide mixes evidence-led sections (2, 5) with practitioner-synthesis and structural-inference sections (3, 6) — flagged inline, not hidden.
- Sets expectation: this is execution detail for organizations that already ran Paper 2's diagnostic and landed on "augmentation."
- **Bundled distribution (decided 2026-08-06):** ships as a Paper 2 + Guide bundle on Payhip, not a standalone product. §0 can assume the reader has just finished Paper 2 rather than re-pitching the diagnostic cold — shorter, more direct opening than a standalone product would need.

### §1 — Reading Your Diagnostic Output (~500w)
- Recap Paper 2 Ch6's 3-question diagnostic (routing frame? role destination? surplus flow?) and 4-quadrant map (Q1–Q4) — a recap, not a re-pitch, since the bundle guarantees the reader has already read Ch6.
- This guide assumes the reader landed in or is aiming for **Q4** (augmentation + adjacent — leverage accumulation). Brief note on Q2 (augmentation + displaced) readers: §2 and §5 still apply, §1 orientation differs slightly.
- No new evidence needed — pure recap/bridge from Paper 2.

### §2 — Role Redesign: Where the AI Gets Delegation Authority (~900w)
- Core design rule from Fügener, Walzner & Gupta (2026, *Management Science* 72(1), 538–557 — now published, no longer forthcoming): automate where *between-task* complementarity is high (task is fully replaceable); augment where *within-task* complementarity is high (human and AI performance converge on the same task); leave humans alone where AI performance lags badly.
- Caution from Fügener et al. (2022): AI should hold delegation authority, not the human — workers have poor metaknowledge of their own capability relative to the AI's and delegate badly when left to call it task-by-task.
- Raisch & Krakowski (2021) tempering point: automation and augmentation aren't a one-time either/or choice — they interact over time. Over-automating erodes future augmentation options; over-augmenting under-captures efficiency. Frame as ongoing portfolio balance, not a one-shot design decision.
- "Missing middle" (Wilson & Daugherty 2018) as an accessible framing device for where Q4 value concentrates — with the causal caveat stated explicitly (correlational, self-selected sample).
- **Practical output for this chapter:** a task-portfolio worksheet pattern (which tasks get full AI delegation, which get shared/negotiated delegation, which stay human-only) — this is the guide's first concrete deliverable-in-text.

### §3 — Vendor Contracts: Buying Augmentation, Not Headcount Reduction (~600w)
- **Open with the evidence-gap disclosure**, not buried in a footnote: no peer-reviewed literature exists yet on AI-specific vendor-contract metric design; this section synthesizes emerging practitioner practice, not established research.
- Draw the clause-structure pattern from the Georgia GTA procurement standard (disclosure, audit rights, performance monitoring) as an adaptable template, explicit that it's a public-sector document being adapted for private-sector use.
- Catalog the concrete clause types practitioners report (Patel 2026): named performance-dimension disclosure, incident-reporting windows, buyer verification rights.
- AnyReach (2026) directional note: BPO contracts shifting toward workflow-resilience/decision-quality clauses alongside — not replacing — cost-savings clauses. Present as one weak-tier signal, not a trend claim on its own.
- Shortest chapter by design — the evidence doesn't support more without overclaiming.

### §4 — Measuring What Matters: Capability Expansion vs. Throughput (~700w)
- Build the chapter around the Brynjolfsson, Li & Raymond (2023) call-center case as the single worked example: 14% productivity gain, concentrated among lower-tenure workers, skill-gap convergence measurable because the deployment was instrumented for it from the start.
- Central point carried from synthesis: **measurement can't retrofit onto an uninstrumented deployment.** This connects directly back to §2 — if role redesign didn't build in skill-tracking, §4's metrics aren't available later.
- Candidate metric categories from Worklytics (2026), explicitly caveated as unvalidated practitioner attempts, not established methodology: time savings, strategic-hours reallocation, skills-uplift rate.
- One methodological note from the Iceberg Index preprint (2026, not yet peer-reviewed): skill-level (not job-level) measurement granularity is what makes capability tracking possible at all — cite as provisional.

### §5 — Where the Surplus Goes: Compensation and Bargaining Design (~900w)
- Central claim, carried straight from synthesis: **surplus does not flow to workers by default.** Every compensation-touching source (EPI, Kellogg et al., Dube 2019, CAP) converges here.
- Kellogg, Valentine & Christin (2020) "6 Rs" of algorithmic control (restrict, recommend, record, rate, replace, reward) as the structural frame — surplus flows through *designed and contested* mechanisms, not automatically.
- EPI's productivity-pay gap: cite direction and structural claim (persistent gap since 1979), disclose CEPR's dispute over the specific multiplier — do not present the number as uncontested.
- Dube (2019) monopsony point: in concentrated local labor markets (a documented Alberta middle-skill feature per Paper 2 Ch3), individual worker exit is a weak surplus-flow mechanism on its own — don't let the guide imply "workers will just negotiate for their share."
- Concrete mechanisms catalog: gainsharing formulas (LegalClarity — verified 2026-08-06 against *NLRB v. Borg-Warner Corp.*, 356 U.S. 342 (1958): gainsharing is accurately described as a mandatory bargaining subject by analogy to the settled "wages" category, though no gainsharing-specific NLRB ruling was found — the guide must state it as "a compensation mechanism under mandatory-bargaining wages," not cite a gainsharing-specific case that doesn't exist), union contract clauses (CAP: advance-notice-of-deployment, joint labor-management AI committees) as non-hypothetical existing examples.
- This is the guide's most normatively loaded and best-evidenced chapter — should carry the most weight in eventual marketing framing.

### §6 — Alberta in Practice: Logistics and the Trades (~500w)
- **Open with the same evidence-gap disclosure style as §3:** no sector-specific empirical data exists for logistics or skilled trades deployments; this section is structural inference from the general literature applied to Alberta's institutional context, mirroring how Paper 2 Ch3 handled the same gap.
- Reuse Paper 2 Ch3's Alberta framing: oil-and-gas-driven mimetic isomorphism toward substitution-framed vendor pitches; largely non-unionized middle-skill economy limits the bargaining mechanisms described in §5; apprenticeship bodies (AIT, ICBA, CLAC) as latent — not yet activated — voice mechanisms.
- No new empirical claims. This chapter's job is applying §2–§5's design rules to a named regional context, not adding evidence.

### §7 — Closing: The Diagnostic Was the Easy Part (~300w)
- Callback to Paper 2 Ch6's forward hook ("the diagnostic surfaces the choice; implementation is a distinct discipline").
- Restate: role redesign (§2) and surplus-flow design (§5) are where the real organizational work happens; §3 and §4 are supporting infrastructure; §6 shows what it looks like applied.
- No new call-to-action beyond the series' existing funnel — this is a bundled companion to Paper 2, not a standalone pitch, so the close doesn't need to sell the guide on its own merits.

---

## Open questions for human review before drafting begins

1. ~~**Pricing/bundling**~~ — **Resolved 2026-08-06: bundled with Paper 2 on Payhip.** §0/§1/§7 updated to assume the reader already owns Paper 2. Flows to Dana (Operations) as the first concrete case for the Payhip bundle-automation question already open in `TODO.md`.
2. ~~**LegalClarity NLRA claim (§5)**~~ — **Resolved 2026-08-06.** Verified against *NLRB v. Borg-Warner Corp.*, 356 U.S. 342 (1958) and the settled "wages" mandatory-bargaining category. Verdict: accurate but by analogy, not a gainsharing-specific ruling — no NLRB case naming gainsharing was found. Guide must frame it as "a compensation mechanism under mandatory-bargaining wages," not imply a gainsharing-specific holding exists. Both source files updated.
3. ~~**Fügener, Walzner & Gupta (2026) citation status**~~ — **Resolved 2026-08-06.** No longer forthcoming — published in *Management Science* 72(1), 538–557. https://doi.org/10.1287/mnsc.2024.05684. Both source files updated to full citation.
4. ~~**Target format**~~ — **Resolved 2026-08-06.** Built as a standalone companion asset: `deployment_guide_worksheet_task_portfolio.md` — a fill-in-yourself Markdown table (task | AI performance vs. human | delegation category | rationale) with plain-English sorting instructions. Ready for James (Product) / Sophia (Marketing) to review as a bundle bonus asset — main guide can stay the WeasyPrint PDF pipeline, worksheet ships alongside it.

---

## Next Steps

Outline only — no chapter prose drafted. All four open questions above are now resolved (2026-08-06). Recommended next step: proceed to drafting under manual/non-ARS-template process, since `academic-paper`'s default APA mode doesn't fit a practitioner-guide format. `academic-paper`'s `plan`/`outline` modes could still assist chapter-level content development if the owner wants Socratic-style planning support per chapter, even though the paper mode itself is a mismatch for final output format.
