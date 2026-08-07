# The Algorithmic Deployment Guide: Executing the Augmentation Path
## AI + Society Series — Companion to Paper 2

*Draft v1 | 2026-08-06 | Status: DRAFT — not reviewed, not published. Word count: ~4,650.*

**AI disclosure:** This guide was produced using AI-assisted research and writing tools. All cited sources have been verified for accuracy and authenticity by the source-verification process documented in `deployment_guide_research_base.md`. Citations are included throughout. No source is fabricated or inferred.

---

## 0. How to Read This Guide

Not every claim in this guide carries the same weight, and I'm not going to pretend otherwise.

Two sections — role redesign and where the surplus goes — are built on peer-reviewed research with a clear, converging answer. I write those with full confidence, because the evidence supports it. Two other sections — vendor contracts and the Alberta case studies — don't have that kind of evidence behind them yet. Nobody has published peer-reviewed research on AI-specific vendor contract design, and nobody has published sector-level data on how augmentation-oriented deployment plays out in logistics or the trades. I'll tell you exactly where that's true, and what I'm giving you instead: the pattern practitioners are converging on, and structural inference from what we do know applied to the sector you're in. That's still useful. It's just not the same thing as a finding, and I won't dress it up as one.

You've read Paper 2. You ran the three-question diagnostic in Chapter 6 and landed on augmentation. This guide is what happens next.

---

## 1. Reading Your Diagnostic Output

Paper 2's diagnostic asked three questions: What's the routing frame — is AI being deployed to reduce headcount or to expand what your people can do? Where's the role destination — when a task is automated, does the displaced worker have somewhere to land? And where does the surplus go — when AI makes your operation more productive, who captures that value?

If you answered augmentation, destination-exists, and surplus-shared-or-shareable, you're aiming for Q4 in the four-quadrant framework: augmentation plus adjacency, the leverage-accumulation quadrant. That's where human-AI complementarity compounds into a durable bargaining asset for your workers instead of a threat to their wages. This guide is written for that quadrant.

If you landed in Q2 — augmentation, but with displacement rather than adjacency — most of what follows still applies. Chapters 2 and 5 (role redesign, surplus flow) are the same conversation whether the AI is expanding an existing role or opening a new one. Chapter 1's framing shifts slightly: your job isn't preventing displacement, it's making sure the displaced worker has a designed landing spot, which is Paper 2's M2 (transition architecture) rather than M3 (leverage accumulation). I'll flag the difference where it matters.

One thing the diagnostic doesn't do, and was never meant to do: it doesn't tell you how to execute. Paper 2 said this explicitly at the end of Chapter 6 — the diagnostic surfaces the choice, implementation is a distinct discipline. That's the gap this guide fills. Everything from here forward assumes you've already decided augmentation is the path. The question now is how you actually build it.

---

## 2. Role Redesign: Where the AI Gets Delegation Authority

Here's the mistake almost every augmentation-oriented deployment makes, and it happens before a single line of a vendor contract gets written: leaving delegation up to the worker, task by task, in the moment.

Fügener and his co-authors ran a controlled study on exactly this question — when human-AI teams work together, does performance improve most when the human decides which tasks to hand to the AI, or when the AI decides which tasks to hand to the human? The AI won, decisively. Human-AI teams only outperformed the AI working alone when the AI held delegation authority. When humans decided task-by-task whether to trust the AI's output, performance dropped. The reason isn't that people are bad at their jobs — it's that people have poor visibility into their own capability relative to the AI's, in real time, under the pressure of actually doing the work. They over-trust when they shouldn't and second-guess when they shouldn't, and there's no reliable pattern to when they'll do which.

That finding tells you something concrete: delegation architecture has to be designed in advance, not left to whoever's doing the task. And the design rule for how to do that comes from a second Fügener paper, published this year in Management Science with two co-authors, Walzner and Gupta. Their framework sorts every task into three categories based on one distinction — is the complementarity between-task or within-task?

Between-task complementarity means the AI can do the entire task, start to finish, at or above human quality. That task gets automated — full AI delegation. Within-task complementarity means AI and human performance are close on the same task, and the highest-quality output comes from combining both — that task gets augmented, with a human-AI split that has to be actively designed. And where AI performance simply lags — data too sparse, stakes too high for the model's current error rate, judgment calls the model has no real basis for — the task stays human-only, at least for now.

This is the design rule you need, and it's the one I built the companion worksheet around. Use `deployment_guide_worksheet_task_portfolio.md` to sort every task in the role or workflow you're redesigning into these three categories before you touch a vendor contract or a performance metric. Don't sort by job title. Sort by task — the same role almost always contains tasks in all three categories, and treating a role as a single delegation decision is how organizations end up either over-automating (eroding the augmentation option they wanted) or over-augmenting (paying for human-AI collaboration on tasks the AI could just do alone).

That erosion risk is worth taking seriously, because Raisch and Krakowski's research is explicit that this isn't a one-time decision. Automation and augmentation interact across time — commit too hard to automation and you lose the augmentation option for that task category entirely; commit too hard to augmentation and you leave efficiency on the table you could have captured. Treat the worksheet as a living document, revisited on a fixed cadence — quarterly is reasonable — not a decision you make once at deployment and never revisit.

What's this worth, concretely? Wilson and Daugherty's research across 1,500 companies found that firms operating in what they call the "missing middle" — the augmentation zone between full automation and unassisted human work — saw materially better revenue and profitability growth than peers who picked one end or the other. I want to be straight about what that number does and doesn't prove: it's a correlation from a large but self-selected sample of companies that were already investing in AI collaboration, and companies capable of making that investment may differ from non-adopters in ways that predict growth on their own. Use the missing-middle framing — it's a genuinely useful mental model. Don't use the growth figures as proof that missing-middle work caused the growth.

---

## 3. Vendor Contracts: Buying Augmentation, Not Headcount Reduction

I need to say this plainly before going further: there is no peer-reviewed research on how to write AI-specific vendor contracts. What follows is a synthesis of what practitioners are actually doing in live deals right now, not an evidence-backed research finding. Treat it as a starting template to adapt, not a settled methodology.

The clearest formal pattern I found comes from an unlikely place — a state government procurement standard. Georgia's Technology Authority published guidelines for responsible AI procurement that require disclosure of how the AI system works, audit rights for the buying organization, and ongoing performance monitoring built into the contract rather than assumed. That's a public-sector document written for a different context, but the clause structure — disclosure, audit rights, monitoring — is the right skeleton to adapt for a private-sector augmentation contract, because it forces the same question a headcount-reduction vendor pitch tries to skip: how will we actually know, after signing, whether this is working the way you said it would?

What are organizations putting in those clauses today? A catalog compiled from current enterprise deals shows three recurring elements: named performance-dimension disclosure (the vendor states, in the contract, exactly what dimensions of performance they're claiming improvement on — not just "productivity," but which specific task and which specific measure), incident-reporting windows (a defined timeline for the vendor to disclose when the system underperforms or fails), and buyer verification rights (the right to independently test the vendor's performance claims rather than take them on faith). None of this is unique to augmentation-oriented deployment — but a substitution-oriented buyer, focused purely on cost reduction, has less reason to demand it. If your vendor contract has no verification rights and no named performance dimensions, that's itself a signal about which path you're actually on, whatever the sales deck says.

There's a directional signal worth mentioning from the outsourcing sector specifically: reporting from the BPO industry suggests contracts are starting to include clauses tied to workflow resilience and decision-quality, alongside — not replacing — the traditional cost-savings clauses. I'm flagging this as the weakest-tier source in this guide's evidence base, a single industry blog, and I'm not asking you to treat it as confirmed. I'm including it because it's directionally consistent with everything else in this section, and because if you're negotiating a BPO-adjacent contract right now, it's worth asking your vendor whether they've seen the same shift.

The bottom line for this section: write the augmentation outcome into the contract as a named, measurable, verifiable term — not an assumption baked into the sales pitch. If you can't specify what "augmentation working" looks like in contract language, you don't yet know what you're buying.

---

## 4. Measuring What Matters: Capability Expansion vs. Throughput

Most organizations measure AI deployment the way they'd measure any operations change: did throughput go up? That's not the wrong question, but it's an incomplete one for an augmentation-oriented deployment, because it can't tell you whether the gain is durable or whether it's building anything in your workforce that survives past this quarter's numbers.

The example to build around is Brynjolfsson, Li, and Raymond's field study of a call-center deployment — I'm not re-verifying this citation here since it's already the empirical anchor for Paper 2's M3 mechanism, but it's worth restating exactly what they measured, because it's the model for this whole chapter. AI-assisted agents saw a 14% productivity gain, and that gain was concentrated among lower-tenure workers. But the more important finding, for this guide's purposes, is what else the data showed: novice agents' resolution patterns converged toward expert patterns faster with AI assistance than without it. That's a measurement of capability expansion, not just output — it captures the skill gap narrowing, not just the throughput rising.

Here's the point I need you to take seriously: that measurement was only possible because the deployment was instrumented to capture it from the start. Skill-convergence tracking isn't something you can bolt onto a system after the fact — it requires that you were recording resolution patterns, comparing them against a benchmark, and tracking the trajectory over time from day one. If your Chapter 2 role redesign didn't build in the data collection for this, your Chapter 4 measurement options are limited to throughput, no matter how much you'd like to measure capability instead. This chapter is downstream of Chapter 2, not independent of it.

Beyond that one rigorous example, capability-expansion measurement in the wild is mostly aspiration rather than validated practice. Practitioner frameworks I found catalog things organizations are attempting to measure — time savings, strategic-hours reallocation (the share of a worker's time freed up for higher-judgment work rather than routine tasks), and self-reported skills-uplift rate. I'm presenting these as candidate categories worth trying, explicitly caveated: none of them have been validated the way the call-center study's skill-convergence measure has. If you adopt one, treat it as an experiment, not an established methodology.

One methodological note worth carrying forward from a recent preprint on AI exposure measurement, not yet peer-reviewed so treat it as provisional: the granularity that makes capability tracking possible is the skill level, not the job level. Measuring at the job or role level will smear over exactly the kind of convergence the call-center study found — you need to be looking at specific skills and specific tasks, the same unit of analysis Chapter 2's worksheet already has you working in.

---

## 5. Where the Surplus Goes: Compensation and Bargaining Design

This is the chapter that matters most, and it's the one with the strongest evidence behind it. Here's the finding, stated plainly: productivity gains do not flow to workers by default. They flow to the organization unless something specific is designed to route them otherwise.

Every source in this guide's research base that touches compensation converges on that point independently. Kellogg and her colleagues, in the strongest peer-reviewed source in this entire bibliography, mapped what they call the "6 Rs" of algorithmic control — restrict, recommend, record, rate, replace, reward — and documented how workers respond when the system is built to extract value rather than share it: informal resistance, workarounds, and what they term "algoactivism," collective organizing specifically around algorithmic management. The structural point underneath all of it: surplus flows through contested, designed mechanisms. It is not automatic, and it is not neutral — management chooses, explicitly or by default, whether the mechanism exists at all.

The Economic Policy Institute's long-running productivity-pay research puts a number on the historical pattern: productivity has grown roughly two-and-a-half to three-and-a-half times faster than typical-worker pay since 1979. I want to be honest about this number rather than just cite it: CEPR and other economists dispute the specific multiplier — the deflator and compensation measures behind it are genuinely contested in the field. What isn't contested is the direction: a real, persistent gap has existed for over four decades, and it doesn't close on its own. Cite this as the structural claim it is, not as a precise statistic. The direction is the point, not the decimal.

Why doesn't it close on its own? Dube's research on labor market concentration gives the mechanism, and it's directly relevant to where you're probably operating: in concentrated local labor markets — which is the documented condition of Alberta's middle-skill economy — an individual worker's ability to just leave for a better offer is a weak lever. If there are only two or three employers who'd hire someone with this skill set in this region, quitting isn't the check on employer power that classical labor-market theory assumes it is. Don't build your surplus-flow design around the assumption that workers will simply negotiate for their share if the deployment is good enough. In a monopsony-adjacent market, that assumption is close to false by construction.

So what does a designed mechanism actually look like? Two concrete examples, both non-hypothetical. Gainsharing plans — formulas that share a portion of productivity gains directly with the workforce that generated them — are, as a compensation mechanism, a mandatory subject of collective bargaining under the National Labor Relations Act everywhere a union is present. I want to be precise about the legal basis here, because I checked it directly against the controlling case: NLRB v. Borg-Warner Corp. established the framework that separates mandatory, permissive, and illegal bargaining subjects, and "wages" — which includes bonuses, profit-sharing, pensions, and by the same logic, gainsharing — falls squarely in the mandatory category. I did not find a specific NLRB ruling naming gainsharing by name, so I'm stating this as what it is: gainsharing is a compensation mechanism that falls under the settled, mandatory-bargaining "wages" category, not a gainsharing-specific legal holding. That's still a real, usable legal foundation — it's just accurate to describe it that way rather than as a bespoke ruling.

The second example is contractual voice, not just compensation: some union contracts now include advance-notice-of-deployment clauses and joint labor-management committees specifically for AI decisions, giving workers a structured seat at the table before a deployment goes live rather than after. I'll disclose plainly that my source for this is an advocacy organization, reporting these as wins for the position they're organized around — treat the clauses themselves as real and checkable, and the framing around them as one side's account.

If your workforce isn't unionized — which describes most of Alberta's middle-skill service economy — these specific legal levers don't apply directly. That doesn't mean surplus-flow design is impossible without a union. It means you have to build the mechanism deliberately, through compensation architecture and career-ladder design, rather than relying on a bargaining structure that isn't there. The point of this whole chapter isn't "unionize." It's: don't assume the surplus finds its way to your workers on its own. It won't. Somebody has to design where it goes.

---

## 6. Alberta in Practice: Logistics and the Trades

Same disclosure as Chapter 3, and for the same reason: I don't have sector-specific data for logistics or the skilled trades in Alberta. Nobody does yet — Future Topic 2 in this series identifies the same gap and is blocked on exactly the organizational partnerships that would produce it. What I can give you is structural inference: applying what the general literature tells us to Alberta's actual institutional context, the same move Paper 2's Chapter 3 already made for the diagnostic itself.

Alberta's middle-skill economy sits inside an oil-and-gas-dominated institutional field, and that field produces a specific bias worth naming: organizations here tend toward substitution-framed deployment not because augmentation is a worse fit for logistics or trades work, but because energy-sector peers set the norm, and vendors selling into this market pitch on headcount-reduction ROI because that's what the field rewards. If you're building an augmentation-oriented deployment here, expect to be swimming against the default framing your vendors and your industry peers will bring to the table — not because the evidence favors substitution, but because the local institutional pattern does.

On the surplus-flow side, Chapter 5's finding about non-unionized markets applies with particular force here: Alberta's middle-skill services economy is largely non-unionized, which means the gainsharing and contractual-voice mechanisms described above aren't available off the shelf. What is available, and underused, are the province's apprenticeship bodies and trades associations — Alberta Apprenticeship and Industry Training, ICBA, CLAC — which have existing precedent for shaping the terms on which new technology enters the trades, even without full collective bargaining power. These are latent surplus-flow and voice mechanisms, not activated ones. Nothing in the literature confirms they'd work the same way for AI deployment as they have for other technology transitions in the trades — that's an inference, not a finding — but they're a more realistic near-term lever than waiting for union density to change.

None of this is sector-specific evidence. It's the general design rules from Chapters 2 through 5, applied to a region whose institutional features — concentrated labor markets, a substitution-biased vendor field, low union density, existing-but-latent trades associations — are documented in Paper 2 and confirmed again here. Treat this chapter as a starting map, not a verified route.

---

## 7. Closing: The Diagnostic Was the Easy Part

Paper 2 ended with a diagnostic because a diagnostic is where you can be certain. Three questions, four quadrants, a clear answer about which path you're on. Everything in this guide has been less certain than that, on purpose, because implementation doesn't offer the same kind of certainty — and pretending otherwise would be exactly the misrepresentation this project's own standards rule out.

Here's what's actually solid: role redesign, at the task level, using the delegation-authority design rule and the worksheet built around it. And surplus-flow design, because the evidence is unambiguous that nothing happens there without deliberate design — the gap doesn't close on its own, and workers don't automatically capture value from a deployment that makes your organization more productive. Those two chapters should carry the weight of your planning.

Vendor contracts and the metrics you use to measure capability are supporting infrastructure — real, worth doing carefully, but built on thinner evidence, and I've told you exactly where that's true rather than smoothing it over. And Alberta's specific conditions are a map for applying all of it here, not a substitute for finding out what actually happens when you do.

The diagnostic told you which quadrant you're aiming for. This guide is what it takes to actually get there. The work now happens in worksheets, contracts, and compensation formulas — not in another framework.
