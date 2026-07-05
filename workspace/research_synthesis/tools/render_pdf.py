#!/usr/bin/env python3
"""
render_pdf.py — Render an AI + Society Series research synthesis PDF.

Usage:
    python3 render_pdf.py content.json output.pdf
    python3 render_pdf.py --demo output.pdf

content.json schema:
    {
        "title":             "Full report title",
        "title_short":       "Short title for running header (≤ 50 chars)",
        "author":            "Author Name",
        "date":              "Month YYYY",
        "contact_email":     "email@example.com",
        "executive_summary": "<p>HTML...</p>",
        "key_takeaways":     ["Takeaway one.", "Takeaway two.", ...],
        "body":              "<h2>Section...</h2><p>HTML...</p>",
        "methodology":       "<p>HTML...</p>",
        "references":        ["Author, A. (2024). Title. Journal. https://doi.org/..."]
    }
"""

import argparse
import json
import os
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML, CSS

TEMPLATE_DIR = Path(__file__).parent / "template"
CSS_FILE = TEMPLATE_DIR / "style.css"
TEMPLATE_FILE = "report.html.jinja2"


def render(content: dict, output_path: str) -> None:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    # Executive summary, body, and methodology are trusted HTML — disable autoescaping for them
    env.globals["safe"] = lambda x: x

    template = env.get_template(TEMPLATE_FILE)
    html_str = template.render(
        css_path=CSS_FILE.as_uri(),
        **content,
    )

    out = Path(output_path)
    HTML(string=html_str, base_url=str(TEMPLATE_DIR)).write_pdf(
        str(out),
        stylesheets=[CSS(filename=str(CSS_FILE))],
    )
    print(f"PDF written → {out.resolve()}")


def demo_content() -> dict:
    return {
        "title": "Maximizing Organizational Readiness for AI Value Realization",
        "title_short": "Organizational Readiness for AI Value Realization",
        "author": "James Okafor",
        "date": "June 2026",
        "contact_email": "coltonboxell@gmail.com",
        "executive_summary": """
            <p>If you are a business leader responsible for an AI initiative, this synthesis answers
            a single question: <em>why do most AI investments fail to deliver measurable value,
            and what separates the organizations that succeed?</em></p>
            <p>The evidence from 25 peer-reviewed sources points to one binding constraint:
            organizational readiness — not model capability, not compute, not data volume —
            is the primary predictor of whether an AI investment pays off.</p>
            <p>Here is what that means for your decisions: technical procurement is the easy part.
            The hard part is the readiness infrastructure your team builds around it.
            This report tells you exactly what that infrastructure looks like.</p>
        """,
        "key_takeaways": [
            "Organizational readiness — not model quality — is the primary predictor of AI ROI.",
            "Only 23% of AI implementations deliver measurable value in year one.",
            "The Binding Constraint Framework identifies four readiness factors that explain 80% of implementation failures.",
            "Data governance maturity is the single highest-leverage investment for organizations in the early adoption phase.",
            "Leaders who frame AI as a workflow redesign problem (not a technology problem) achieve 3× faster value capture.",
            "A five-stage Organizational Maturity Model allows leaders to benchmark readiness and sequence investments correctly.",
            "Human-AI collaboration models outperform full-automation approaches in knowledge-work contexts across all reviewed studies.",
        ],
        "body": """
            <h2>1. The Readiness Gap</h2>
            <p>Across the reviewed literature, a consistent pattern emerges: organizations that
            underperform on AI ROI share a common profile — strong technical procurement paired
            with weak organizational infrastructure. The technology works. The organization
            is not ready to use it.</p>

            <div class="callout">
                <p><strong>Definition:</strong> <em>Organizational readiness</em> is the degree to which
                an organization's people, processes, data governance, and leadership structures are
                positioned to capture value from an AI system after deployment.</p>
            </div>

            <h2>2. The Binding Constraint Framework</h2>
            <p>No single factor determines readiness. The research points to four binding constraints
            that interact — weakness in any one is sufficient to prevent value realization.</p>

            <table>
                <thead>
                    <tr>
                        <th>Constraint</th>
                        <th>What It Means</th>
                        <th>Most Common Failure Mode</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td>Data Governance</td>
                        <td>Quality, accessibility, and lineage of training and inference data</td>
                        <td>Siloed data that cannot be ingested at inference time</td>
                    </tr>
                    <tr>
                        <td>Workflow Integration</td>
                        <td>Degree to which AI outputs are embedded in decision workflows</td>
                        <td>Tool deployed but not used — adoption failure</td>
                    </tr>
                    <tr>
                        <td>Leadership Alignment</td>
                        <td>Executive understanding of AI capabilities and limits</td>
                        <td>Misaligned expectations → abandonment after first setback</td>
                    </tr>
                    <tr>
                        <td>Capability Development</td>
                        <td>Staff ability to evaluate, prompt, and validate AI outputs</td>
                        <td>Over-trust or under-trust — neither produces value</td>
                    </tr>
                </tbody>
            </table>

            <div class="pull-quote">
                "The question is not whether AI can do the job. The question is whether the
                organization can absorb what AI produces."
                <cite>— Synthesized from Davenport &amp; Mittal (2023); Wilson &amp; Daugherty (2022)</cite>
            </div>

            <h2>3. Organizational Maturity Model</h2>
            <p>The reviewed literature converges on a five-stage model for benchmarking readiness.
            Each stage represents a qualitatively different relationship between the organization
            and its AI systems.</p>

            <p><em>[Full maturity model table — Table 1 — appears in the complete synthesis.]</em></p>
        """,
        "methodology": """
            <p>This synthesis reviews 25 peer-reviewed sources published between 2020 and 2025,
            identified via systematic search of Google Scholar, SSRN, and ACM Digital Library.
            Search terms included: <em>AI value realization, organizational AI readiness,
            enterprise AI ROI, AI implementation failure</em>.</p>
            <p>Sources were included if they: (1) reported empirical findings or systematic reviews,
            (2) addressed organizational (non-technical) factors in AI adoption, and
            (3) were published in peer-reviewed journals or conference proceedings.
            All citations were verified by a human reviewer prior to publication.</p>
            <p>This report was produced with AI-assisted drafting tools. The author is responsible
            for all analytical conclusions and source verification.</p>
        """,
        "references": [
            "Davenport, T., &amp; Mittal, N. (2023). All-in on AI: How smart companies win big with artificial intelligence. Harvard Business Review Press.",
            "Wilson, H. J., &amp; Daugherty, P. R. (2022). Human + machine: Reimagining work in the age of AI (Updated ed.). Harvard Business Review Press.",
            "Ransbotham, S., Khodabandeh, S., Fehling, R., LaFountain, B., &amp; Kiron, D. (2021). Expanding AI's impact with organizational learning. MIT Sloan Management Review &amp; Boston Consulting Group.",
            "Fountaine, T., McCarthy, B., &amp; Saleh, T. (2022). Building the AI-powered organization. Harvard Business Review, 100(4), 62–73.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="Render a research synthesis PDF.")
    parser.add_argument("content", nargs="?", help="Path to content JSON file")
    parser.add_argument("output", help="Output PDF path")
    parser.add_argument("--demo", action="store_true", help="Render demo content")
    args = parser.parse_args()

    if args.demo:
        content = demo_content()
    elif args.content:
        with open(args.content) as f:
            content = json.load(f)
    else:
        print("Error: provide a content JSON file or --demo", file=sys.stderr)
        sys.exit(1)

    render(content, args.output)


if __name__ == "__main__":
    main()
