#!/opt/hermes/.venv/bin/python3
"""
build_process_summary_json.py
Convert ai_workforce_process_summary.md → process_summary_content.json for render_pdf.py.
"""

import json
import os
import re
from pathlib import Path

import markdown as md

OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
DRAFT = Path(f"{OS_ROOT}/workspace/research_synthesis/product/ai_workforce_process_summary.md")
OUT   = Path(f"{OS_ROOT}/workspace/research_synthesis/product/process_summary_content.json")

EXTENSIONS = ["tables", "md_in_html", "fenced_code"]

def to_html(text: str) -> str:
    return md.markdown(text.strip(), extensions=EXTENSIONS)

raw = DRAFT.read_text()

# Strip the H1 title block (first 4 lines)
lines = raw.split("\n")
# Find first ## heading after the metadata block
body_start = 0
for i, line in enumerate(lines):
    if line.startswith("## 1."):
        body_start = i
        break

header_block = "\n".join(lines[:body_start])
body_raw = "\n".join(lines[body_start:])

# Extract key metadata from header block
author = "Colton Boxell"
date = "July 2026"

# Build exec summary from header block
exec_html = (
    "<p>This document records the full creation process for <em>AI and the Workforce: "
    "Displacement, Augmentation, and the Distribution of Gains</em> — Paper 2 in the "
    "AI + Society Series. It covers all pipeline stages, human decision points, revision "
    "rationale, and the tool record for the human-AI collaboration that produced the paper.</p>"
    "<p>Pipeline: ARS Academic Pipeline v3.11.1. Final output: "
    "<code>ai_workforce_FINAL.pdf</code> (304 KB). Pipeline completed July 2026.</p>"
)

key_takeaways = [
    "The paper passed through 10 pipeline stages: Research, Write, Integrity, Review, Revise, Re-Review, Final Integrity, Finalize, and Process Summary.",
    "The primary lever thesis was reframed at Stage 3 review from a comparative claim to a mechanistically precise gateway lever framing, resolving the Devil's Advocate CRITICAL issue.",
    "Adjacency was operationalized from Dell'Acqua et al.'s (2023) jagged frontier boundary condition — performance impact binary — at the user's direction during Stage 4 revision.",
    "Nine human decision points shaped the paper; five future topics were deferred to FUTURE_TOPICS.md for subsequent papers and digital products.",
    "The stop-slop audit at Stage 5 raised prose quality from 31/50 to 41/50 across ~20 targeted edits before PDF finalization.",
    "The jagged frontier figure (Figure 1) was generated in matplotlib using the Dell'Acqua et al. aggregate cluster values only; all limitations and inferences are declared in the caption.",
]

body_html = to_html(body_raw)

content = {
    "title":             "Paper Creation Process Record: AI and the Workforce",
    "title_short":       "Process Record — Paper 2",
    "author":            author,
    "date":              date,
    "contact_email":     "coltonboxell@gmail.com",
    "executive_summary": exec_html,
    "key_takeaways":     key_takeaways,
    "body":              body_html,
    "methodology":       (
        "<h3>About This Document</h3>"
        "<p>This process record was generated at Stage 6 of the ARS Academic Pipeline v3.11.1. "
        "It documents the human-AI collaboration history for Paper 2 of the AI + Society Series. "
        "Decision rationale is recorded as stated by the author during the pipeline session. "
        "Tool versions reflect the hermes venv environment at time of generation.</p>"
    ),
    "references":        [],
}

OUT.write_text(json.dumps(content, indent=2, ensure_ascii=False))
print(f"process_summary_content.json written → {OUT}")
print(f"  body length: {len(body_html):,} chars")
