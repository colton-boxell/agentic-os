#!/opt/hermes/.venv/bin/python3
"""
build_deployment_guide_content_json.py
Convert deployment_guide_draft_v1.md → deployment_guide_content.json for render_pdf.py.

Unlike ai_workforce (an academic-format paper), this guide has no formal
References section in the draft body — sources are cited inline in prose,
per lit-review-mode research base. References for the content.json schema
are hand-lifted from deployment_guide_research_base.md's annotated
bibliography (verified sources only) rather than parsed out of the draft.
"""

import json
import os
import re
from pathlib import Path

import markdown as md

OS_ROOT = os.environ.get("OS_ROOT") or str(Path(__file__).resolve().parents[3])
DRAFT = Path(f"{OS_ROOT}/workspace/research_synthesis/product/deployment_guide_draft_v1.md")
OUT   = Path(f"{OS_ROOT}/workspace/research_synthesis/product/deployment_guide_content.json")

EXTENSIONS = ["tables", "md_in_html", "fenced_code"]


def to_html(text: str) -> str:
    return md.markdown(text.strip(), extensions=EXTENSIONS)


raw = DRAFT.read_text()

# Strip header block down to (and including) the first "---"
raw = re.sub(r'^#.*?\n\*\*Thesis:.*?\*\*.*?\n+---\s*\n+', '', raw,
             flags=re.DOTALL | re.MULTILINE, count=1)

# AI disclosure lives in the draft header, not in the body — lift it separately.
disclosure_match = re.search(r'\*\*AI disclosure:\*\* (.+?)\n', DRAFT.read_text())
disclosure = disclosure_match.group(1).strip() if disclosure_match else ""

thesis_match = re.search(r'\*\*Thesis:\*\* (.+?)\n', DRAFT.read_text())
thesis = thesis_match.group(1).strip() if thesis_match else ""

body_html = to_html(raw)

# Executive summary = Section 0 ("How to Read This Guide") + the thesis statement
sec0_match = re.search(r'<h2[^>]*>0\. How to Read This Guide</h2>(.*?)<h2', body_html, re.DOTALL)
sec0_html = sec0_match.group(1).strip() if sec0_match else ""
exec_summary = f"<p><strong>Thesis:</strong> {thesis}</p>" + sec0_html

key_takeaways = [
    "Landing in the augmentation quadrant is a diagnosis, not an outcome — it only produces shared-surplus results if delegation authority and surplus flow are deliberately designed.",
    "Sort tasks, not job titles: between-task complementarity means full AI delegation; within-task complementarity means an actively designed human-AI split; where AI performance lags, the task stays human-only (Fügener et al., 2022, 2026).",
    "Productivity gains do not flow to workers by default. They flow through designed mechanisms — gainsharing, contractual voice, career-ladder architecture — or they don't flow at all.",
    "Write the augmentation outcome into vendor contracts as a named, measurable, verifiable term — not an assumption baked into the sales pitch.",
    "Capability-expansion measurement (skill-gap convergence) requires instrumentation from day one — it can't be bolted on after deployment.",
    "In concentrated local labor markets, individual worker exit is a weak check on employer power — surplus-flow design can't assume workers will simply negotiate for their share.",
    "This guide ships bundled with Paper 2 (AI and the Workforce) — the diagnostic and the execution are one continuous piece of work, not two separate purchases.",
]

methodology_html = (
    "<h3>AI Disclosure</h3>"
    + f"<p>{disclosure}</p>"
    + "<h3>Evidence Posture</h3>"
    + to_html(
        "This guide draws on `lit-review`-mode research (annotated bibliography + synthesis, "
        "not a systematic/PRISMA search) sufficient for a practitioner guide's evidentiary claims. "
        "Two sections (role redesign, surplus flow) are built on peer-reviewed, converging evidence "
        "and written with full confidence. Two sections (vendor contracts, Alberta case studies) "
        "have no peer-reviewed literature behind them yet — this is disclosed explicitly in those "
        "sections rather than smoothed into research-finding prose."
    )
)

references = [
    "Fügener, A., Grahl, J., Gupta, A., &amp; Ketter, W. (2022). Cognitive challenges in human–artificial intelligence collaboration: Investigating the path toward productive delegation. Information Systems Research, 33(2), 678–696. https://doi.org/10.1287/isre.2021.1079",
    "Fügener, A., Walzner, D., &amp; Gupta, A. (2026). Roles of artificial intelligence in collaboration with humans: Automation, augmentation, and the future of work. Management Science, 72(1), 538–557. https://doi.org/10.1287/mnsc.2024.05684",
    "Raisch, S., &amp; Krakowski, S. (2021). Artificial intelligence and management: The automation–augmentation paradox. Academy of Management Review, 46(1), 192–210. https://doi.org/10.5465/amr.2018.0072",
    "Wilson, H. J., &amp; Daugherty, P. R. (2018). Collaborative intelligence: Humans and AI are joining forces. Harvard Business Review, 96(4), 114–123.",
    "Georgia Technology Authority. (2025). Procurement of AI Tools: Guidelines for Responsible Use (GS-25-002). https://gta-psg.georgia.gov/psg/procurement-ai-tools-guidelines-responsible-use-gs-25-002",
    "Patel, O. (2026). The AI procurement and contracts toolkit: 10 practical resources. Substack (AI Governance).",
    "AnyReach. (2026). Enterprise buyers are adding AI clauses to BPO contracts — here's what they say. Industry blog.",
    "Brynjolfsson, E., Li, D., &amp; Raymond, L. R. (2023). Generative AI at work.",
    "The Iceberg Index: Measuring skills-centered exposure in the AI economy. (2026). arXiv preprint. https://arxiv.org/pdf/2510.25137",
    "Worklytics. (2026). How to measure employee AI productivity accurately. Industry blog.",
    "Kellogg, K. C., Valentine, M. A., &amp; Christin, A. (2020). Algorithms at work: The new contested terrain of control. Academy of Management Annals, 14(1), 366–410.",
    "Economic Policy Institute. (2026). The productivity–pay gap. https://www.epi.org/productivity-pay-gap/",
    "LegalClarity. (2026). What is gainsharing? Plans, formulas, and legal rules. Legal explainer.",
    "NLRB v. Borg-Warner Corp., 356 U.S. 342 (1958).",
    "Center for American Progress. (2026). Unions give workers a voice over how AI affects their jobs.",
    "Dube, A. (2019). Monopsony and employer power.",
]

content = {
    "title": "The Algorithmic Deployment Guide: Executing the Augmentation Path",
    "title_short": "The Algorithmic Deployment Guide",
    "author": "Colton Boxell",
    "date": "August 2026",
    "contact_email": "coltonboxell@gmail.com",
    "brief_name": "The Chinook Brief",
    "executive_summary": exec_summary,
    "key_takeaways": key_takeaways,
    "body": body_html,
    "methodology": methodology_html,
    "references": references,
}

OUT.write_text(json.dumps(content, indent=2, ensure_ascii=False))
print(f"content.json written → {OUT}")
print(f"  body length:   {len(body_html):,} chars")
print(f"  references:    {len(references)}")
print(f"  key takeaways: {len(key_takeaways)}")
