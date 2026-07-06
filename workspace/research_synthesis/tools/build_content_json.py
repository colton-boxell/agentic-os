#!/opt/hermes/.venv/bin/python3
"""
build_content_json.py
Convert ai_workforce_draft_v2.md → content.json for render_pdf.py.

Splits the markdown into the schema fields expected by render_pdf.py:
  title, title_short, author, date, contact_email,
  executive_summary, key_takeaways, body, methodology, references
"""

import json
import os
import re
import sys
from pathlib import Path

import markdown as md

OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
DRAFT  = Path(f"{OS_ROOT}/workspace/research_synthesis/product/ai_workforce_draft_v2.md")
OUT    = Path(f"{OS_ROOT}/workspace/research_synthesis/product/ai_workforce_content.json")
FIG1   = Path(f"{OS_ROOT}/workspace/research_synthesis/figures/fig1_jagged_frontier.png")

# ── Markdown extensions ────────────────────────────────────────────────────────
EXTENSIONS = ["tables", "md_in_html", "fenced_code"]

def to_html(text: str) -> str:
    return md.markdown(text.strip(), extensions=EXTENSIONS)

def to_html_para(text: str) -> str:
    """Wrap plain text in <p> tags, converting newlines to paragraphs."""
    paras = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    return "".join(f"<p>{p}</p>" for p in paras)


# ── Read draft ─────────────────────────────────────────────────────────────────
raw = DRAFT.read_text()

# Strip the header block (title + series + draft marker)
raw = re.sub(r'^#.*?\n\*\*Draft v2\.0.*?\*\*\s*\n+---\s*\n+', '', raw,
             flags=re.DOTALL | re.MULTILINE, count=1)

# ── Split out references section ───────────────────────────────────────────────
ref_match = re.search(r'^## References\s*\n(.*)', raw, re.DOTALL | re.MULTILINE)
if ref_match:
    ref_block = ref_match.group(1).strip()
    body_raw  = raw[:ref_match.start()]
else:
    ref_block = ""
    body_raw  = raw

# Parse references into a list (one per non-empty line)
references = [line.strip() for line in ref_block.splitlines() if line.strip()]

# ── Split out boilerplate sections ─────────────────────────────────────────────
# Remove Data Availability, Ethics, Author Contributions, COI, Funding, AI Disclosure
boilerplate_pat = re.compile(
    r'^## (Data Availability|Ethics Declaration|Author Contributions|'
    r'Conflict of Interest|Funding|AI Disclosure).*?(?=^## |\Z)',
    re.DOTALL | re.MULTILINE
)
body_raw = boilerplate_pat.sub('', body_raw)

# ── Split out Limitations section → methodology field ─────────────────────────
lim_match = re.search(r'^## Limitations\s*\n(.*?)(?=^## |\Z)', body_raw,
                       re.DOTALL | re.MULTILINE)
if lim_match:
    limitations_raw = lim_match.group(1).strip()
    body_raw = body_raw[:lim_match.start()] + body_raw[lim_match.end():]
else:
    limitations_raw = ""

# ── Convert figure reference → HTML img tag ────────────────────────────────────
# The markdown has: ![caption](../figures/fig1_jagged_frontier.png)
# followed by an italicised caption paragraph.
# Replace with a proper <figure> block using absolute path for WeasyPrint.
fig_pattern = re.compile(
    r'!\[Figure 1\.[^\]]*\]\([^)]+\)\s*\n\s*\*(Figure 1\.[^*]+)\*',
    re.DOTALL
)

fig_html = (
    f'<figure style="margin: 2em 0; text-align: center;">'
    f'<img src="file://{FIG1.resolve()}" '
    f'     alt="Figure 1. The Jagged AI Frontier and Quadrant Positioning" '
    f'     style="width: 100%; display: block; border: 1px solid #ddd;" />'
    f'<figcaption style="font-size: 0.82em; color: #555; margin-top: 0.6em; text-align: left;">'
    f'<strong>Figure 1.</strong> The jagged AI frontier and quadrant positioning. '
    f'Inside/outside frontier classification derived from Dell\'Acqua et al. (2023). '
    f'Task Y values are aggregate cluster means (inside: +40%; outside: −19%); '
    f'per-task performance scores are not published. Frontier polyline is illustrative. '
    f'Adjacency band (shaded) is a structural interpretation by the authors. '
    f'◆ Logistics and HVAC positions are structural inferences; neither sector appears '
    f'in Dell\'Acqua et al.\'s original sample.'
    f'</figcaption></figure>'
)

body_raw = fig_pattern.sub(fig_html, body_raw)

# ── Convert INSIGHT callouts → styled div ─────────────────────────────────────
def replace_insight(m):
    text = m.group(1).strip()
    return f'\n<div class="callout"><strong>Insight:</strong> {text}</div>\n'

body_raw = re.sub(r'\*\*INSIGHT \d+: (.*?)\*\*', replace_insight, body_raw)

# ── Convert quadrant mapping table ────────────────────────────────────────────
# markdown tables extension handles this; no special treatment needed.

# ── Convert body to HTML ───────────────────────────────────────────────────────
body_html = to_html(body_raw)

# Fix heading level — markdown ## becomes <h2>, which is correct for the template.

# ── Build executive summary (Introduction section prose only) ─────────────────
intro_match = re.search(
    r'<h2[^>]*>1\. Introduction</h2>(.*?)<h2',
    body_html, re.DOTALL
)
exec_summary = intro_match.group(1).strip() if intro_match else ""

# ── Key takeaways (fixed for this paper) ─────────────────────────────────────
key_takeaways = [
    "Implementation design — the pre-deployment choice between substitution and augmentation — is the practitioner-accessible gateway lever determining who captures AI productivity gains.",
    "Workers sort into four quadrants defined by two variables: task-frontier proximity (market-determined) and implementation design (organization-determined). Only one of those is within the practitioner's control.",
    "Quadrant 3 (substitution + adjacent) produces invisible harm: workers face continuous repricing of their task value without triggering displacement classification or reskilling support.",
    "Middle-skill workers in logistics face active Q3 risk; workers in skilled trades (HVAC) have a structural floor on substitution — but surplus flow to the worker remains a design choice.",
    "Organizations default to substitution because bounded rationality favours measurable short-horizon metrics, and institutional isomorphism spreads substitution templates across sectors.",
    "The three-question diagnostic (routing frame / role destination / surplus flow) surfaces the distributional content of AI deployment decisions before momentum makes them structural.",
    "Augmentation-oriented design is a superior-performing strategy: complementarity-oriented firms achieve 2–3× greater long-run productivity gains than substitution-oriented peers.",
]

# ── Methodology field (Limitations) ───────────────────────────────────────────
methodology_html = (
    "<h3>Methodology</h3>"
    + to_html_para(
        "The methodology is narrative synthesis. Sources were screened against three relevance "
        "criteria: peer-reviewed theoretical or empirical grounding; direct relevance to the "
        "M1/M2/M3 mechanisms; and methodological transparency. Twenty-seven sources meet these "
        "criteria, exceeding the series minimum of 25."
    )
    + "<h3>Limitations</h3>"
    + to_html(limitations_raw)
)

# ── Assemble content dict ─────────────────────────────────────────────────────
content = {
    "title":             "AI and the Workforce: Displacement, Augmentation, and the Distribution of Gains",
    "title_short":       "AI and the Workforce",
    "author":            "Colton Boxell",
    "date":              "July 2026",
    "contact_email":     "coltonboxell@gmail.com",
    "brief_name":        "The Chinook Brief",
    "executive_summary": exec_summary,
    "key_takeaways":     key_takeaways,
    "body":              body_html,
    "methodology":       methodology_html,
    "references":        references,
}

OUT.write_text(json.dumps(content, indent=2, ensure_ascii=False))
print(f"content.json written → {OUT}")
print(f"  body length:      {len(body_html):,} chars")
print(f"  references:       {len(references)}")
print(f"  key takeaways:    {len(key_takeaways)}")
