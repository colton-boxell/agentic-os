# Dana Kowalski — Current Memory
*As of: 2026-06-14 | Stage: Pre-revenue, PDF pipeline production-ready*

---

## Pipeline Status

| Component | Status | Blocker |
|---|---|---|
| ARS deep-research (Claude Code) | Operational | None |
| ARS academic-paper (Claude Code) | Operational | None |
| WeasyPrint PDF generator | Operational — replaces ReportLab entirely | None |
| LinkedIn post drafting workflow | Not yet built | No blocker — can start now |
| Human review gate | Defined (60-second approval step) | None — procedural |
| Buffer scheduling | Not yet set up | Payhip/Buffer accounts not yet created |
| Payhip storefront | Not yet live | Owner action required |

---

## Toolchain Inventory

| Tool | Purpose | Tier | Monthly Cost | Status |
|---|---|---|---|---|
| Claude Code | Research, paper writing, PDF generation, post drafting | Existing subscription | Included | Active |
| WeasyPrint 69+ (Python) | PDF generation from HTML/CSS — replaces ReportLab | Open source | $0 | Active |
| Jinja2 (Python) | HTML template rendering | Open source | $0 | Active |
| Source Serif 4 (vendored TTF) | Brand body font — 4 weights pinned in repo | SIL OFL | $0 | Active |
| Payhip | Digital storefront | Free (5% fee) | $0 fixed | Not yet set up |
| Buffer | LinkedIn post scheduling | Free (3 channels, 10 posts) | $0 | Not yet set up |
| LinkedIn | Distribution channel | Free | $0 | Active — Creator Mode not yet enabled |

**Total current toolchain cost: $0 incremental** (Claude Code already owned)

---

## Pipeline Scripts (Built)

| Script | Location | Purpose | Status |
|---|---|---|---|
| `render_pdf.py` | `tools/` | Renders content.json → branded PDF | Production-ready |
| `template/report.html.jinja2` | `tools/template/` | Jinja2 template enforcing standard section order | Production-ready |
| `template/style.css` | `tools/template/` | Brand CSS — all design decisions encoded here | Production-ready |
| `template/fonts/` | `tools/template/fonts/` | Source Serif 4 TTFs (4 weights, vendored) | Vendored |

**Usage:** `python3 tools/render_pdf.py content.json output.pdf`

**content.json fields:** `title`, `title_short`, `author`, `date`, `contact_email`, `executive_summary`, `key_takeaways[]`, `body`, `methodology`, `references[]`

ReportLab scripts are deprecated. All PDF generation goes through render_pdf.py.

---

## Planned Pipeline Architecture (Full)

```python
# Conceptual pipeline — not yet built end-to-end

def research_synthesis_pipeline(topic: str, human_approved: bool = False):
    # Stage 1: Research
    research = ars_deep_research(topic)           # Claude Code ARS skill
    
    # Stage 2: Paper
    paper = ars_academic_paper(research)           # Claude Code ARS skill
    
    # Stage 3: PDF generation
    pdf_path = render_pdf("tools/render_pdf.py", content_json, design_system)  # WeasyPrint
    
    # Stage 4: LinkedIn post drafts
    post_drafts = draft_linkedin_posts(paper, n=3) # Claude Code prompt
    
    # Stage 5: HUMAN GATE — owner reviews PDF and post drafts
    # Pipeline pauses here. Owner approves or requests revision.
    assert human_approved, "Human approval required before publishing"
    
    # Stage 6: Schedule post (manual step via Buffer)
    # Owner logs into Buffer, selects approved draft, schedules
    
    # Stage 7: List on Payhip (manual step)
    # Owner logs into Payhip, uploads PDF, sets price, publishes
```

---

## Security Configuration (Current State)

- No secrets or credentials are stored in any project file
- No `.env` file exists yet — will be created when API keys are needed
- `.gitignore` template needed: will block `*.env`, `credentials.json`, `*.key`, `__pycache__/`
- No version control repository initialized yet for this project

---

## Immediate Build Tasks (Priority Order)

1. **LinkedIn post drafting Claude Code workflow** — highest value, no dependencies, can build now
2. **Buffer account setup** — owner creates account; Dana documents the scheduling workflow
3. **Payhip storefront setup** — owner creates account; Dana documents the product listing workflow
4. **Full pipeline integration** — connects all stages into a single runnable workflow
5. **`.gitignore` and project security baseline** — before any credentials are introduced

~~Design system module~~ — complete. Design system lives in `tools/template/style.css`.

---

## Deferred Build Queue

| Component | Trigger | Estimated Build Time |
|---|---|---|
| Pricing optimizer agent | 50 cumulative sales | 1–2 days |
| LinkedIn analytics ingestion | 500 followers | 1 day |
| Automated citation verification | First product reissue failure | 2–3 days |
| Dual-version PDF generator | Strategic approval post month-6 review | 1 day |

---

## Prose Quality — Stop Slop Skill

**When producing or reviewing any wording destined for a PDF (body, executive summary, key takeaways, methodology, callouts, pull quotes), invoke `/stop-slop` before finalising.**

Skill installed at: `~/.claude/skills/stop-slop/`
Full application scope and scoring threshold documented in `operations/TEMPLATE.md` under "Prose Quality Gate."

This is a mandatory step in the render checklist. The render checklist lives in `operations/TEMPLATE.md`.

---

## Known Technical Risks

- **LinkedIn personal profile API:** Unofficial API access is prohibited. All LinkedIn automation routes through Buffer (approved) or native scheduler only.
- **PDF file size:** Branded PDFs are ~67KB — well within Payhip limits. Monitor as content grows.
- **WeasyPrint version:** Pin to 69.x in requirements.txt. Breaking changes occur between major versions.
- **Font vendoring is mandatory:** Source Serif 4 TTFs must ship with the template directory. WeasyPrint silently falls back on missing fonts — no error, undetectable regression. Never rely on OS fonts.
- **No rgba() in CSS:** WeasyPrint 69 has documented issues with stacked transparency in table cells. All colours in style.css are explicit hex values.
- **Buffer free tier limit:** 10 scheduled posts maximum. At 3x/week posting, this covers ~3 weeks. Owner must clear the queue regularly or upgrade to Buffer Essentials ($6/month).
