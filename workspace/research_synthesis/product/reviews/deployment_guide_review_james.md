# Deployment Guide Review — james
_Generated 2026-08-07T23:33:25Z via Hermes/OmniRoute (advisory, not a publish action)_

**VERDICT: APPROVE WITH NOTES**

The deployment guide itself is excellent on research integrity — it honestly discloses evidence strength per section, accurately represents sources, and never smooths over gaps. Specific strengths:

- **§2–§5 caveats are precise**: Wilson & Daugherty growth claim explicitly called correlational/self-selected (line 52); EPI multiplier dispute disclosed (line 90); gainsharing legal basis accurately framed as falling under "wages" category via *Borg-Warner*, not a gainsharing-specific NLRB ruling (lines 94–95); vendor contracts and Alberta sections explicitly flagged as practitioner synthesis/structural inference, not peer-reviewed findings.
- **Citations trace to research_base**: All key sources (Fügener 2022/2026, Raisch & Krakowski, Kellogg et al., Brynjolfsson et al., Georgia TA, *Borg-Warner*) are verifiable with DOIs/case citations in `deployment_guide_research_base.md`.
- **AI disclosure present and complete** (line 6).

**Two issues in the Payhip bundle listing copy (`payhip_listing_bundle_draft.md`):**

1. **Line 22**: "29 independently verifiable peer-reviewed and institutional sources" — `ai_workforce_content.json` lists 27 references. Either the full paper has 2 more, or this count is off. Needs verification before publish.

2. **Line 9**: "2 to 3 times long-run productivity for firms that invest in augmentation" — presented as an unambiguous research finding. The source appears to be Brynjolfsson, Rock & Syverson (2021) "Productivity J-curve," which argues complementary intangibles drive delayed but larger gains — a theoretical mechanism, not a direct 2–3× empirical estimate. The guide itself never makes this claim this bluntly. Soften to "complementarity-oriented firms achieve substantially greater long-run productivity gains" or cite the specific paper.

3. **Line 9**: "14% productivity gains in AI-assisted knowledge work" — the Brynjolfsson et al. (2023) study is a call-center customer-service deployment. "Knowledge work" is a stretch; keep "AI-assisted work" or specify the context.

The guide is ship-ready. Fix the bundle copy counts and framing before listing.
