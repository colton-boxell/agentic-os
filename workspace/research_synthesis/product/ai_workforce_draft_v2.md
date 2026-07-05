# AI and the Workforce: Displacement, Augmentation, and the Distribution of Gains

**AI + Society Series — Paper 2**
**Draft v2.0 — Stage 4 Revision**

---

## 1. Introduction

Across consulting, legal drafting, software development, and customer support, studies consistently find that AI-enabled workers complete tasks faster, produce higher-quality outputs, and extend their effective skill range (Brynjolfsson et al., 2021; Dell'Acqua et al., 2023; Noy & Zhang, 2023). The productivity case is settled.

The contested question, rarely examined, is who captures those gains. A 14% average productivity increase across 5,179 customer service agents does not translate automatically into a 14% increase in the wages, employment security, or career leverage of those agents (Brynjolfsson et al., 2023). Productivity and distribution are separate mechanisms. Organizations close that gap, or leave it open, through design decisions made before AI touches the workers it will affect.

This paper is the second in the AI + Society Series. The first paper, *Organizational Readiness for AI*, examined the preconditions organizations must satisfy to realize AI value at all. This paper begins where that one ended: assuming readiness exists, it asks which workers benefit when AI is deployed, and why. The answer turns on a single variable, implementation design: the organizational choice, made pre-deployment, to use AI primarily to substitute for workers or primarily to augment them.

The methodology is narrative synthesis. This paper occupies the practitioner-academic synthesis genre: its apparatus is academic (peer-reviewed sources, APA 7.0 citation, narrative synthesis methodology) while its intended audience spans technology strategists, operations leaders, and labour economics scholars who bear responsibility for implementation decisions. Sources were screened against three relevance criteria: peer-reviewed theoretical or empirical grounding; direct relevance to the M1 (implementation design), M2 (transition architecture), or M3 (worker leverage) mechanisms developed below; and a minimum standard of methodological transparency. Twenty-seven sources meet these criteria, exceeding the series minimum of 25. Seminal works older than ten years are included where they provide the foundational framework for subsequent empirical research — Autor, Levy, and Murnane's (2003) task-based model of technological displacement and Kotter's (1995) organizational change framework are two such anchors. The primary unit of analysis is the organizational role — the bundle of tasks assigned to a position — rather than the individual worker or the firm as a whole. In large organizations, different roles may simultaneously occupy different quadrant positions; the diagnostic framework in Chapter 6 applies at the level of the individual deployment decision.

Implementation design is not the only force shaping labour market outcomes from AI. Competitive pressure, market structure, technology capability, and capital allocation priorities all constrain the menu of available choices. Implementation design is the practitioner-accessible gateway lever: the organizational decision that determines whether augmentation investment reaches its J-curve inflection point, and whether productivity gains distribute beyond the capital that deployed them. That lever is set before deployment begins, before structural forces narrow the available options, which is why it matters most.

This paper takes a utilitarian orientation. An organization that deploys AI for optimal purpose, substituting where substitution is most efficient and augmenting where human-AI complementarity exceeds either alone, maximizes goods and services produced while preserving and expanding the worker capability base that underpins long-run productive capacity. The horizon is steady-state harmony: a condition in which AI efficiency and worker security are structurally complementary. The performance case and the ethical case converge on the same implementation decision.

---

## 2. The Distributional Paradox

Aggregate task-level AI gains and economy-wide distributional gains do not converge automatically. That gap is structural, produced by the terms on which AI is deployed.

Brynjolfsson et al. (2021) document that organizations adopting AI for human-machine complementarity realize productivity gains two to three times higher over three to eight years than those using AI primarily for labor substitution, following the classic J-curve pattern: short-term disruption, medium-term reorganization, long-term outperformance. Their key contribution is establishing the J-curve as an organizational outcome shaped by deployment choices. This paper extends that structure to the individual worker level. Worker-level J-curves exist, but their shape is not uniform. Two variables jointly determine the trajectory: task-frontier proximity, a market-level condition outside any single organization's control; and implementation design, an organizational choice made before deployment.

The task-based model of technological displacement, formalized by Autor, Levy, and Murnane (2003), underpins the concept of task-frontier proximity. AI predominantly automates routine and codifiable tasks, those specifiable as a set of rules and executable algorithmically. Tasks requiring non-routine cognitive judgment, physical dexterity in variable environments, or interpersonal coordination remain outside the current frontier. Workers whose core task bundle sits within that frontier face displacement risk; workers whose tasks are near the frontier but not yet automatable face adjacency risk.

**Defining adjacency.** A task is "adjacent" to the AI frontier when it falls within the AI capability envelope on some dimensions — the information retrieval, pattern-matching, or decision-support component — but outside it on others, typically the physical execution, contextual judgment, or relational components. Dell'Acqua et al. (2023) document the jagged frontier: the uneven boundary between tasks AI handles with high quality and tasks where AI assistance degrades performance. The frontier is not a smooth curve advancing uniformly across task categories; it advances in peaks (structured cognitive work, pattern recognition, text generation) and troughs (physical dexterity, contextual judgment, relational trust). Adjacent workers — those in Q3 and Q4 below — occupy the band of task bundles that span this jagged edge: partially inside AI capability on some dimensions, partially outside it on others. Figure 1 illustrates this structure conceptually.

![Figure 1. The Jagged AI Frontier and Quadrant Positioning](../figures/fig1_jagged_frontier.png)

*Figure 1. The jagged AI frontier and quadrant positioning. Inside/outside frontier classification derived from Dell'Acqua et al. (2023). Task Y values are aggregate cluster means (inside: +40%; outside: −19%); per-task performance scores are not published. Frontier polyline is illustrative. The naïve smooth frontier (grey dashed) shows what a monotonic task-complexity model would predict; the actual frontier (red solid) shows the empirical irregularity. Adjacency band (shaded) is a structural interpretation by the authors: tasks approaching Y = 0 from below, where implementation design determines whether frontier advance produces Q3 harm or Q4 leverage. ◆ Logistics and HVAC positions are structural inferences from task-layer analysis; neither sector appears in Dell'Acqua et al.'s original sample.*

The frontier boundary itself is not stable: Eloundou et al. (2023) find that large language models expose a range of professional occupations — including legal, financial, and technical roles previously considered automation-resistant — to significant task-level displacement, advancing the frontier into domains Autor, Levy, and Murnane could not have anticipated.

**INSIGHT 1: Worker J-curve shape is determined by quadrant position — jointly set by task-frontier proximity (market) and implementation design (organizational choice).**

Four quadrants, formed by crossing task-frontier proximity (displaced vs. adjacent) with implementation design (substitution vs. augmentation), structure the analysis:

**Quadrant 1 (Q1): Substitution + Displaced.** Workers whose core tasks sit at or inside the AI frontier, in substitution-oriented organizations, face a permanent J-curve trough. Acemoglu and Restrepo (2022) document that so-so automation — technology that replaces labor without generating new tasks at sufficient scale — produces weak or negative reinstatement signals. Workers in Q1 lose roles without the creation of adjacent opportunities to absorb them.

**Quadrant 2 (Q2): Augmentation + Displaced.** Workers whose tasks are automated but whose organization deploys AI for augmentation face a different trajectory. Complementarity-oriented firms redesign roles rather than eliminate positions, creating task portfolios that combine human judgment with AI capability (Brynjolfsson et al., 2021). The J-curve recovers. Displaced workers have a destination.

**Quadrant 3 (Q3): Substitution + Adjacent.** Workers whose tasks are near but not yet at the frontier, in substitution-oriented organizations, face what this paper terms frontier-adjacency harm. The OECD (2023) documents that 27% of jobs sit in high-risk automation exposure categories, with middle-skill occupations disproportionately represented. In substitution frames, adjacent tasks are continuously benchmarked against AI performance rather than augmented by it — creating ongoing wage pressure and replaceability signals without triggering formal displacement or retraining support. This quadrant produces invisible harm: workers not classified as displaced who nonetheless face eroding task value.

The structural logic of Q3 prevalence follows directly from how AI frontiers advance. The jagged frontier does not move uniformly across all task categories simultaneously; it advances incrementally, leaving a broad band of tasks adjacent to but not yet within AI capability. At any given point in that expansion, the adjacency pool — workers in Q3 — will logically be larger than the pool of workers whose tasks have already crossed the frontier into Q1. Frontier-adjacency is the leading edge of displacement risk, not its aftermath.

**Quadrant 4 (Q4): Augmentation + Adjacent.** Within the frontier, AI-augmented workers achieve roughly 40% performance gains (Dell'Acqua et al., 2023). Workers in adjacent tasks, in augmentation-oriented firms, benefit from frontier expansion: their task portfolios grow, accumulating human-AI complementarity as a durable asset.

### The Worker's Position

For workers, the quadrant framework reveals a structural fact that workforce planning and policy rarely surface. Q1 and Q2 workers have already crossed the frontier — their situation is visible, measurable, and the subject of existing displacement support structures. Q3 and Q4 workers have not crossed it yet. The Q3 worker — the most common position at the frontier's leading edge — is employed, classified as stable, and outside the scope of any displacement support mechanism, while facing continuous repricing of her task value as the frontier advances toward her. She does not know she is in Q3. Q4 is the same worker's position in an augmentation-oriented firm: her task portfolio expands rather than erodes as the frontier advances. The quadrant she occupies is not determined by her task structure alone. It is determined by her employer's implementation design choice.

### The Organizational Frame

For organizations, the quadrant framework maps a decision, not a discovery. The market determines the row — frontier proximity is a feature of the technology landscape that no single firm controls. The organization determines the column — substitution or augmentation — and that choice is made before deployment, in briefs and contracts, before the AI system is selected. An organization choosing a substitution frame does not discover that its workers land in Q1 and Q3; it routes them there. That routing is the practitioner-accessible gateway — and it is set before structural forces foreclose alternatives.

---

## 3. Middle-Skill Workers in the Quadrant

The distributional paradox is sharpest for middle-skill workers. Frey and Osborne (2017) estimate that 47% of U.S. employment is at high risk of computerization, with middle-skill occupational categories most exposed. The World Economic Forum (2023) projects that 83 million jobs will be displaced and 69 million created globally by 2027 — a net displacement that falls disproportionately on the middle of the skill distribution, where occupational categories are broad enough to include both frontier-exposed task bundles and substantial non-routine judgment components.

This paper grounds the quadrant analysis in two sectors: logistics and skilled trades (HVAC), chosen to represent the range of middle-skill exposure — one in active frontier-transition, the other a case study in augmentation's structural logic.

Logistics coordination is the clearest current site of Q1 risk. Routing optimization, load planning, carrier selection, and freight tracking — the core task bundle of a logistics coordinator — sit at or near the current AI capability frontier. Richey et al. (2023) find that AI adoption in logistics and supply chain management is accelerating across route planning and demand forecasting, with the primary value case built on labor cost reduction rather than workforce capability expansion. Acemoglu and Restrepo (2022) find weak reinstatement signals in logistics automation: the new tasks created by AI systems require different skills than the tasks displaced, at different pay scales, with limited internal transition pathways.

The HVAC trades present a structurally different case. An HVAC technician diagnosing a failed heat exchanger in a commercial system is not performing a task AI can replicate: the physical access, contextual judgment, and in-system interaction required are outside current AI capabilities. The structural floor on substitution is the physical execution layer itself. An HVAC firm deploying AI diagnostic tools is, by the nature of the work, deploying augmentation — it cannot substitute for the technician because the value-generating task is inaccessible to AI. What AI provides is better preparation: fault prediction models, service history pattern matching, and thermal imaging analysis that reduce diagnostic time and increase first-visit resolution rates (ACHR News, 2023). The structural point does not require peer-reviewed sector data: the productive value resides in a physical task layer that AI cannot reach; augmentation is therefore the only available frame. Whether the efficiency gains flow to the technician or to the firm as margin is the Q4/M3 question examined in Chapter 6.

**INSIGHT 2: Frontier-adjacency (Q3) is the structural risk most likely to affect middle-skill workers at any point in the AI frontier's advance — because adjacency is logically prior to displacement: the frontier must pass through the adjacency band before workers are displaced into Q1.**

The Q3 condition is not a predicted aggregate outcome but a structural inference about timing and sequence. Autor (2022) documents the wage stagnation mechanism for middle-skill workers in previous technological transitions: as capability expands into adjacent task territory, workers in substitution-oriented environments face continuous repricing against the technological performance benchmark without triggering displacement classifications or support mechanisms. The World Economic Forum (2023) estimates that 44% of workers will face significant skill disruption within five years — a figure dominated by adjacency effects, because frontier advance creates adjacency before it creates displacement.

### The Worker's Position

For the logistics coordinator, the quadrant question is not abstract. In a substitution-oriented operation, her trajectory follows Q3 toward Q1: each advance of the AI capability frontier into routing and carrier selection reduces the task value she can command, before any formal displacement event occurs. She is employed, not displaced. Her harm is invisible. In an augmentation-oriented operation, the same coordinator is in Q4: her role expands to include AI system oversight, exception handling, and carrier relationship management — tasks that require contextual judgment the AI does not replicate. The frontier advance does not diminish her task portfolio; it extends it. The HVAC technician's structural position offers a version of hope that the logistics coordinator's does not: the physical execution layer is a structural floor on substitution that no current AI capability can breach. For middle-skill workers in trades where physical presence and contextual judgment are the value, Q4 is not aspirational — it is the only available frame. The question is whether the surplus that augmentation generates reaches the worker, or stops at the firm.

### The Organizational Frame

The logistics-to-HVAC contrast clarifies what implementation design controls. In logistics, the substitution frame is a choice: the same AI capability that routes an operation into Q3 harm for its workers could, with different framing, route it into Q4 leverage. The routing optimization AI does not dictate whether the coordinator is benchmarked against it or empowered by it — that is determined by the deployment brief. In HVAC, the augmentation frame is structurally enforced by task architecture: but the surplus flow is still a design choice. An HVAC employer who captures all AI-enabled efficiency gains as margin while the technician's compensation remains static has produced a Q4 task structure with Q3 distributional outcomes. The M3 mechanism — whether the productivity gains the augmented worker generates reach her — is addressed in Chapter 4. The M3 mechanism, anchored empirically in Brynjolfsson et al.'s (2023) call centre context, is inferred rather than directly demonstrated for logistics and trades sectors; each sector's M3 potential depends on the organization's ability to generate, structure, and analyze deployment performance data — a prerequisite examined in the first paper of this series.

---

## 4. Implementation Design as Distributional Lever

The organizational choice between substitution and augmentation is made before deployment, in framing decisions that appear technical but carry distributional content. Westerman, Bonnet, and McAfee (2014) draw the foundational distinction between digitization — using technology to replicate existing processes at lower cost — and digital transformation — redesigning processes around new technological capabilities. Applied to the labor market, digitization of labor is substitution: AI replicates the worker's output more cheaply. Transformation of labor is augmentation: AI expands what the worker can produce.

This framing distinction has immediate operational consequences. A substitution frame asks: which of this role's tasks can AI perform, and at what cost reduction? An augmentation frame asks: which of this role's tasks can AI enhance, and what new capabilities does that create? The two questions produce different answers, different role architectures, and different distributional outcomes from the same AI technology.

**INSIGHT 3: Implementation design is a distributional choice made before deployment — the routing frame determines which quadrant column workers land in.**

### The Organizational Frame

Organizations default to substitution for structural reasons, not failures of awareness. March and Simon (1958) establish that organizations satisfice rather than optimize: bounded rationality constrains decision-makers to the most readily measurable options available. Substitution ROI is immediate, measurable, and contractible — cost per transaction reduced, headcount freed, throughput achieved with fewer workers. Augmentation ROI is diffuse and delayed: the J-curve's outperformance materializes over three to eight years (Brynjolfsson et al., 2021), not in the annual budget cycle where implementation decisions are approved. Under bounded rationality, organizations choose the metric they can measure, which is almost always the substitution metric.

DiMaggio and Powell (1983) add the institutional dimension. Organizations do not make implementation design choices in isolation; they make them in institutional fields where peers, consultants, and vendors establish what "AI deployment" looks like in a given sector. Mimetic isomorphism — copying what successful peers do — means that when the dominant pattern in a sector is substitution-oriented AI (typically because early adopters built the vendor ROI case around headcount reduction), later adopters follow that template regardless of whether it serves their specific workforce composition. In Alberta's oil-and-gas-adjacent economy, this institutional dynamic is particularly pronounced: capital discipline shaped by commodity cycle risk produces strong mimetic pressure toward measurable, short-horizon cost metrics. AI vendors selling into Alberta's logistics and service sectors build ROI cases around substitution because that is what the institutional field rewards. The three-question diagnostic in Chapter 6 is designed to interrupt this institutional default — not by claiming that competitive pressure and market structure are irrelevant, but by surfacing the implementation design question at the moment when it is still a question rather than a structural consequence.

Kellogg, Valentine, and Christin (2020) document that algorithmic management infrastructure creates a contested terrain — workers, middle managers, and firms each exercise agency in how benchmarking tools are applied — suggesting that the augmentation path is not solely an employer choice. Workers who understand the quadrant framework can advocate for Q4 design within the deployment process, and middle managers who grasp the J-curve can make the case for augmentation framing in investment reviews. This contested terrain is noted here as context; a fuller treatment of worker and professional association agency in implementation design belongs in subsequent work.

Kotter (1995) finds that 70% of major organizational change initiatives fail, typically because organizations underestimate the institutional redesign required to embed new capabilities. Augmentation-oriented AI deployment is a transformation initiative in Kotter's sense: it requires role redesign, management retraining, and changes to performance measurement frameworks. Substitution-oriented deployment is an efficiency initiative requiring far less organizational change because it operates within existing role structures rather than redesigning them. The implementation design choice is therefore also a change management choice. Organizations choosing substitution frames decline to make the institutional investment that augmentation requires. Brynjolfsson and McAfee (2014) locate the primary challenge of the machine age in institutional redesign: organizations must reconfigure structures, incentives, and roles to realize complementarity gains rather than defaulting to substitution efficiency.

### The Worker's Position

The evidence for implementation design as the practitioner-accessible distributional gateway comes from three domains, each showing that identical AI capability distributes differently depending on the frame in which it is deployed.

In professional services, Noy and Zhang (2023) find that generative AI provides 18% quality gain and 40% time reduction for professional writers. In substitution frames, the time reduction is captured as cost reduction: fewer writers produce the same volume. In augmentation frames, the time reduction enables writers to take on more complex, higher-value work, expanding their task portfolio and increasing their output value. The AI capability is identical; the distributional outcome is determined by the frame, and that frame determines what trajectory the writer's career follows.

In software development, Peng et al. (2023) document a 55.8% productivity gain for developers using AI coding tools. Organizations using coding AI to reduce headcount realize cost savings that flow to capital. Organizations using coding AI to increase each developer's effective scope — enabling full-stack work, faster iteration, and more ambitious system design — realize gains that partially flow to developers as expanded roles and increased leverage. The same productivity gain reaches different people depending on the deployment frame.

The most direct evidence for the middle-skill augmentation pathway comes from Brynjolfsson et al. (2023), whose call center study provides M3's primary empirical anchor. Across 5,179 agents, access to a generative AI assistant increased productivity by 14% on average — with gains concentrated at 34% for novice and low-skilled workers, while experienced agents were minimally affected. The AI effectively transferred the tacit knowledge of high-performers to newer workers, narrowing the internal skill gap and increasing productive contribution from the bottom of the distribution. This is augmentation-oriented design in operation: the deployment brief specified improved agent capability, not headcount reduction. The frame determined the distributional outcome.

This mechanism is inferred rather than directly tested for logistics and skilled trades contexts. The call centre environment is structurally specific — cognitively intensive, extensively monitored, and operating with an AI tool purpose-built to encode and transfer explicit knowledge within a high-structure task environment. Whether the tacit-knowledge-transfer mechanism generalizes to sectors with stronger physical execution and contextual judgment components depends on the organization's capacity to generate the deployment performance data that M3 requires — a binding constraint addressed in Paper 1 of this series, with the empirical investigation it calls for reserved for future work.

---

## 5. Outcomes Across the Quadrant

The four quadrants produce structurally different outcomes across the M1–M2–M3 causal chain, revealing why implementation design is the load-bearing gateway variable and why transition architecture (M2) cannot substitute for augmentation-oriented design (M1).

### The Worker's Position

**Q1 — Permanent trough, M2 stranded.** Workers displaced by substitution-oriented AI in roles at the task frontier face the combination Acemoglu and Restrepo (2022) identify in so-so automation: labor displacement without sufficient reinstatement. M2 transition architecture — reskilling programs, transition support, career pathway investment — requires a destination. In Q1, the substitution frame that produced displacement did not generate those roles internally; the reinstatement signal Acemoglu and Restrepo (2022) find is weak or absent. M2 investment strands: the reskilling is real, but the destination is not. For the Q1 worker, the J-curve trough has no recovery leg.

**Q3 — Invisible harm, M2 absent.** The Q3 dynamic is the most consequential for workforce policy because it is structurally invisible. Frontier-adjacency harm does not trigger displacement classification, unemployment insurance, or reskilling program eligibility. Workers in Q3 are employed. Their harm is wage stagnation and eroding task value, not job loss. Autor (2022) documents this mechanism for middle-skill workers whose nominal employment remained stable while real wages and career mobility declined over the 2000s and 2010s. AI frontier expansion will intensify this dynamic as the adjacency pool grows. M2 is not merely stranded in Q3 — it is never triggered, because Q3 workers are classified as employed rather than displaced. The worker in Q3 carries a precarious stability: employed in a role whose task value is declining in real time, without the classification that would entitle her to support.

**Q2 — J-curve recovery, M2 functional.** Workers displaced in augmentation-oriented firms face the same initial disruption but a structurally different trajectory. Complementarity-oriented firms achieve two to three times the long-run productivity gains precisely because the augmentation investment generates new roles that absorb displaced workers (Brynjolfsson et al., 2021). M2 is functional in Q2 because M1 created destination roles: reskilling in Q2 has a landing destination. The J-curve recovers.

**Q4 — Leverage accumulation, M3 operational.** The tacit knowledge transfer mechanism Brynjolfsson et al. (2023) document — where AI encodes high-performer knowledge and makes it accessible to lower-skilled workers — is M3 in its most direct empirical form. Workers in Q4 develop human-AI complementarity as a durable skill asset. That asset constitutes leverage: in competitive labour markets, workers with demonstrated capability in AI-augmented task portfolios can price that capability against the market.

**INSIGHT 4: Augmentation-oriented design raises non-executive worker productivity by 14% and narrows the internal skill gap — the empirical foundation of M3 in its most documented form.**

**INSIGHT 5: Transition architecture (M2) is downstream of M1. Reskilling strands without augmented role destinations. Q3 workers are not classified as needing reskilling at all.**

### The Organizational Frame

From the organizational perspective, the quadrant distribution carries direct performance consequences. Q1 and Q3 substitution frames produce a short-run efficiency advantage — measurable, immediate, and legible to investors — at the cost of the J-curve's long-run outperformance. Organizations that route their workforce into Q1 and Q3 capture cost savings that organizations routing into Q2 and Q4 forgo in the short run. The J-curve is precisely this: a period of underperformance relative to substitution-oriented competitors, followed by an inflection point where complementarity gains compound. Brynjolfsson et al. (2021) document that the augmentation advantage materializes over three to eight years, which is the same horizon over which the substitution-oriented efficiency gain plateaus and workforce erosion effects compound.

The monopsony dynamic identified by Manning (2021) and Dube et al. (2020) qualifies the Q4 M3 mechanism from the organizational frame. In labor markets with concentrated employer power — common in regional logistics, trades, and service economies, including many Alberta regional contexts — the competitive pressure that normally forces productivity gains to reach workers is reduced. Q4 may generate worker productivity gains without generating wage gains: if workers cannot credibly exit to augmentation-oriented competitors, their leverage accumulation does not translate into bargaining leverage. M3 operates most powerfully where labour market competition is sufficient to make worker capability priceable. In monopsony-adjacent markets, minimum wage floors, portable benefit structures, or professional association advocacy may be necessary to activate it.

Kellogg, Valentine, and Christin (2020) find that where augmentation-oriented design does produce Q4 leverage, workers and professional associations can become active advocates for it — contesting substitution-oriented algorithmic management within the same firms. In sectors where workers have professional standing, union representation, or apprenticeship-body relationships, this advocacy can shape the deployment brief before it is finalized. Even in Alberta's largely non-unionized middle-skill service economy, professional associations in the skilled trades (ICBA, CLAC, industry apprenticeship boards) have established precedent for influencing technology adoption terms. These institutions are an underutilized M3 activation mechanism, particularly in Q3 contexts where workers and their associations may not yet recognize the quadrant position their industry occupies.

Even within Q4, augmentation-oriented deployment can coexist with intensive algorithmic monitoring of AI-enhanced work. The surplus flow question — diagnostic Question 3 in Chapter 6 — addresses this partially: monitoring data used to evaluate performance against AI-augmented benchmarks may constitute a new form of organizational control even within a formally augmentation-oriented frame. This dimension warrants explicit attention in deployment design and is reserved for fuller treatment in subsequent work.

---

## 6. Diagnostic Framework

Operations leaders rarely label AI deployment decisions as distributional choices. Those decisions are made in project briefs, vendor contracts, and technology evaluations using the language of efficiency, cost reduction, and automation potential. The distributional content is typically invisible to the people making those calls.

The three-question diagnostic surfaces that content before deployment. It maps directly to the 4-quadrant framework and applies to any operations leader, technology strategist, or HR leader working on AI deployment planning. In most large organizations, AI implementation decisions are cross-functional: finance shapes the ROI case, IT selects the vendor, HR assesses role impact, and legal reviews compliance. The operations leader working through this diagnostic contributes a distributional analysis to that cross-functional process, ensuring the distributional question is visible before momentum makes it structural.

**Question 1: What is the routing frame?**

Identify whether the stated objective of the AI deployment is cost reduction or capability expansion. Cost-reduction frames are substitution-oriented by default: the success metric is labor cost saved, headcount reduced, or throughput achieved with fewer workers. Capability-expansion frames are augmentation-oriented by default: the success metric is output quality improved, task scope expanded, or worker productivity increased.

The routing frame is typically explicit in vendor RFPs, executive briefs, and board-level investment rationales. An AI deployment framed as reducing order processing costs by 25% is a Q1 or Q3 routing signal. An AI deployment framed as enabling logistics coordinators to manage 40% more complex portfolios is a Q4 routing signal. Both may use identical technology. The frame determines the quadrant column, and it is set before the system is selected. Institutional isomorphism means this frame is often carried into the organization by vendors or consultants whose ROI templates are built around substitution metrics; recognizing this is the first diagnostic act.

**Question 2: What is the role destination?**

Identify whether workers in roles being transformed have defined destinations in the post-AI organizational structure. A role destination is a specific position, task portfolio, or career pathway that exists in the organizational chart and is accessible to workers whose current roles are being redesigned.

Absence of role destinations in an AI deployment plan is a diagnostic marker for Q1 or Q3 design. Presence of specific destinations — defined task portfolios, training pathways, and performance frameworks for post-AI roles — is a marker for Q2 or Q4 design. Acemoglu and Johnson (2023) argue that the historical pattern in which technology creates new tasks to absorb displaced workers depends on active institutional investment in creating those tasks — it does not occur automatically. The role destination question forces that investment to be explicit before deployment rather than hoped for afterward.

**Question 3: Where does the productivity surplus flow?**

Identify the mechanism by which AI productivity gains are shared with the workers generating them. In substitution frames, productivity surplus flows to capital: cost reduction is captured as margin, and worker compensation is unchanged or declines. In augmentation frames, a portion of the surplus flows to workers through expanded roles, enhanced compensation, or increased task leverage.

The Brynjolfsson et al. (2023) mechanism is instructive: the productivity gains accrued to the firm as resolved issues per hour, but the distributional gain to workers came through reduced performance anxiety for novices, faster skill acquisition, and improved standing relative to senior workers. Surplus need not flow as direct wage increases to constitute M3 leverage; it can flow as reduced skill gap, faster career progression, or enhanced task autonomy. The question is whether any mechanism for worker-directed surplus flow exists in the deployment design.

**Quadrant Mapping Table**

| Routing Frame | Role Destination | Surplus Flow | Quadrant |
|---|---|---|---|
| Cost reduction | None (displacement) | Capital | Q1 |
| Capability expansion | Defined | Workers + Capital | Q2 |
| Cost reduction | None (adjacency) | Capital | Q3 |
| Capability expansion | Expanding | Workers + Capital | Q4 |

This diagnostic is the second in a two-paper sequence. The first paper in this series, *Organizational Readiness for AI*, established readiness as a necessary condition: an organization that cannot implement AI effectively cannot realize its gains. The three-question diagnostic here identifies implementation design as the gateway condition for equitable distribution. An organization that is fully ready for AI but deploys it in a substitution frame is equipped to produce Q1 and Q3 outcomes efficiently.

The diagnostic surfaces the choice. The operations leader applying it, contributing a distributional analysis to the cross-functional deployment process, has the best available view of which workers are affected, which task bundles are at risk, and what role destinations are organizationally credible. The implementation architecture that follows a Q4 routing decision is a distinct practice domain; this paper's contribution is ensuring the question is visible before it becomes a structural consequence.

---

## 7. Conclusion

AI productivity gains are real. The distributional question is whether organizations deploy AI with awareness of where those gains land — and whether that awareness changes the choices made.

The 4-quadrant framework maps what organizations design, not what passively happens to workers. The column, substitution or augmentation, is selected before deployment. Q1 permanent trough is the outcome of a substitution frame deployed against workers whose tasks sit within the AI frontier. Q3 frontier-adjacency harm is the outcome of a substitution frame deployed against adjacent workers who face continuous repricing of their task value, without triggering the support mechanisms designed for displacement. Organizations author those outcomes in project briefs, vendor contracts, and executive rationales, before any worker encounters the AI system.

Market structure, competitive intensity, labour market concentration, and capital allocation priorities all shape the terrain within which implementation decisions are made. Implementation design is the first decision, preceding and partially shaping how those structural forces play out at the level of individual roles. An organization facing intense competitive pressure in a commoditized market faces a constrained menu; implementation design does not resolve that constraint. Within the menu that market structure permits, the augmentation frame reaches the J-curve inflection point that the substitution frame forecloses. The practitioner-accessible gateway is real, bounded by competitive pressure and market structure, and available before those forces narrow the menu.

Augmentation-oriented design is a superior-performing strategy whose gains distribute more broadly; the worker capability base it expands is also the productive asset it depends on. Brynjolfsson et al. (2021) document two to three times the long-run productivity gains from complementarity-oriented deployment. The M3 mechanism documented by Brynjolfsson et al. (2023) raises non-executive worker productivity by 14% while narrowing the internal skill gap.

The steady-state horizon is a condition in which AI efficiency and worker security are structurally complementary: organizations that deploy AI for augmentation realize superior long-run performance because they expand the productive capability of their workforce rather than replacing it, while workers in those organizations develop human-AI complementarity as a durable asset rather than watching their task value erode. AI adoption alone does not deliver that horizon. Implementation decisions, made before AI touches workers, construct it or foreclose it.

Operations leaders, HR departments, and executives make those decisions in briefs and contracts, before deployment, when structural outcomes are still undetermined. The three-question diagnostic surfaces the choices — routing frame, role destination, surplus flow — at the moment when changing them is still possible. The performance case and the ethical case converge on the same decision, before deployment forecloses it.

---

## Limitations

This paper relies on narrative synthesis rather than systematic review or meta-analysis, which limits the precision of effect size comparisons across studies. The empirical anchor for M3 (Brynjolfsson et al., 2023) derives from a single industry context (customer service) with a specific AI implementation design; the call centre environment is structurally distinctive — cognitively intensive, extensively monitored, and operating with an AI tool designed for explicit knowledge transfer within a high-structure task environment — and generalizability to logistics, skilled trades, and other middle-skill sectors requires sector-specific investigation. The HVAC skilled trades discussion relies on the structural logic of the task layer rather than peer-reviewed empirical studies; industry reports are cited where referenced. The monopsony qualifier on M3 is theoretically grounded but lacks direct empirical test in AI-augmented contexts. The substitution/augmentation binary framework simplifies a spectrum of implementation choices; real deployments may blend both approaches across different role categories or over time. The institutional analysis of organizational decision-making under bounded rationality and isomorphism is contextually framed toward Alberta's institutional environment; deployment dynamics may differ substantially in coordinated market economies with stronger co-determination traditions. This paper focuses on productivity and distributional effects; it does not address the sociology of work and employment relations literature — including varieties of capitalism, collective labour institutions, and worker-directed technology assessment — which constitutes a parallel tradition with significant implications for the mechanisms described here, and which is developed in forthcoming work in this series.

---

## Data Availability Statement

This paper is a narrative research synthesis. No new empirical data were collected or analyzed. All source materials are published works available through the citations provided.

## Ethics Declaration

This paper synthesizes published research and presents theoretical analysis. No human subjects research, data collection, or personally identifiable information was involved.

## Author Contributions

Conceptualization: primary author. Literature search and screening: primary author. Theoretical framework development: primary author. Writing — original draft: primary author with AI-assisted drafting (see AI Disclosure). Writing — review and editing: primary author.

## Conflict of Interest Statement

The author declares no conflicts of interest.

## Funding

No external funding was received for this work.

## AI Disclosure

This paper was produced using Claude (Anthropic) as a writing and synthesis assistant, operating within the ARS academic pipeline (v3.11.1). The theoretical framework, thesis, chapter plan, and editorial judgment are the author's own. AI assistance was used for draft generation, citation search support, and structural organization. The author reviewed and is responsible for all content.

---

## References

Acemoglu, D., & Johnson, S. (2023). *Power and progress: Our thousand-year struggle over technology and prosperity*. PublicAffairs.

Acemoglu, D., & Restrepo, P. (2019). Automation and new tasks: How technology displaces and reinstates labor. *Journal of Economic Perspectives*, *33*(2), 3–30. https://doi.org/10.1257/jep.33.2.3

Acemoglu, D., & Restrepo, P. (2022). Tasks, automation, and the rise in US wage inequality. *Econometrica*, *90*(5), 1973–2016. https://doi.org/10.3982/ECTA18461

ACHR News. (2023, March 15). *How AI and IoT help fill the HVAC technician gap*. https://www.achrnews.com/articles/164737-how-ai-and-iot-help-fill-the-hvac-technician-gap

Autor, D., Levy, F., & Murnane, R. J. (2003). The skill content of recent technological change: An empirical exploration. *Quarterly Journal of Economics*, *118*(4), 1279–1333. https://doi.org/10.1162/003355303322552801

Autor, D. H. (2015). Why are there still so many jobs? The history and future of workplace automation. *Journal of Economic Perspectives*, *29*(3), 3–30. https://doi.org/10.1257/jep.29.3.3

Autor, D., Mindell, D., & Reynolds, E. (2022). *The work of the future: Building better jobs in an age of intelligent machines*. MIT Press.

Brynjolfsson, E., Li, D., & Raymond, L. R. (2023). *Generative AI at work* (NBER Working Paper No. 31161). National Bureau of Economic Research. https://doi.org/10.3386/w31161

Brynjolfsson, E., & McAfee, A. (2014). *The second machine age: Work, progress, and prosperity in a time of brilliant technologies*. W. W. Norton & Company.

Brynjolfsson, E., Rock, D., & Syverson, C. (2021). The productivity J-curve: How intangibles complement general purpose technologies. *American Economic Journal: Macroeconomics*, *13*(1), 333–372. https://doi.org/10.1257/mac.20180386

Dell'Acqua, F., McFowland, E., III, Mollick, E. R., Lifshitz-Assaf, H., Kellogg, K., Rajendran, S., Krayer, L., Candelon, F., & Lakhani, K. R. (2023). *Navigating the jagged technological frontier: Field experimental evidence of the effects of AI on knowledge worker productivity and quality* (Harvard Business School Working Paper 24-013). https://doi.org/10.2139/ssrn.4573321

DiMaggio, P. J., & Powell, W. W. (1983). The iron cage revisited: Institutional isomorphism and collective rationality in organizational fields. *American Sociological Review*, *48*(2), 147–160. https://doi.org/10.2307/2095101

Dube, A., Jacobs, J., Naidu, S., & Suri, S. (2020). Monopsony in online labor markets. *American Economic Review: Insights*, *2*(1), 33–46. https://doi.org/10.1257/aeri.20180150

Eloundou, T., Manning, S., Mishkin, P., & Rock, D. (2023). *GPTs are GPTs: An early look at the labor market impact potential of large language models* (arXiv:2303.10130). arXiv. https://doi.org/10.48550/arXiv.2303.10130

Frey, C. B., & Osborne, M. A. (2017). The future of employment: How susceptible are jobs to computerisation? *Technological Forecasting and Social Change*, *114*, 254–280. https://doi.org/10.1016/j.techfore.2016.08.019

Kellogg, K. C., Valentine, M. A., & Christin, A. (2020). Algorithms at work: The new contested terrain of control. *Academy of Management Annals*, *14*(1), 366–410. https://doi.org/10.5465/annals.2018.0174

Kotter, J. P. (1995). Leading change: Why transformation efforts fail. *Harvard Business Review*, *73*(2), 59–67.

Manning, A. (2021). Monopsony in labor markets: A review. *ILR Review*, *74*(1), 3–26. https://doi.org/10.1177/0019793920922499

March, J. G., & Simon, H. A. (1958). *Organizations*. John Wiley.

Noy, S., & Zhang, W. (2023). Experimental evidence on the productivity effects of generative artificial intelligence. *Science*, *381*(6654), 187–192. https://doi.org/10.1126/science.adh2586

OECD. (2023). *OECD Employment Outlook 2023: Artificial intelligence and the labour market*. OECD Publishing. https://doi.org/10.1787/08785bba-en

Peng, S., Kalliamvakou, E., Cihon, P., & Demirer, M. (2023). *The impact of AI on developer productivity: Evidence from GitHub Copilot* (arXiv:2302.06590). arXiv. https://doi.org/10.48550/arXiv.2302.06590

Richey, R. G., Jr., Roath, A. S., Adams, F. G., & Wieland, A. (2023). A research agenda for artificial intelligence in logistics and supply chain management. *Journal of Business Logistics*, *44*(4), 329–345. https://doi.org/10.1111/jbl.12364

Westerman, G., Bonnet, D., & McAfee, A. (2014). *Leading digital: Turning technology into business transformation*. Harvard Business Review Press.

World Economic Forum. (2023). *The Future of Jobs Report 2023*. World Economic Forum. https://www.weforum.org/publications/the-future-of-jobs-report-2023/
