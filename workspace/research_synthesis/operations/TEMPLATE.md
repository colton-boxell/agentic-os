# PDF Template Reference — AI + Society Series
*Maintained by Dana Kowalski (Operations) | Last updated: 2026-06-14*
*Engine: WeasyPrint 69+ | Render command: `python3 tools/render_pdf.py content.json output.pdf`*

---

## File Locations

| File | Path | Purpose |
|---|---|---|
| Renderer | `tools/render_pdf.py` | CLI entry point — reads content.json, renders PDF |
| HTML template | `tools/template/report.html.jinja2` | Jinja2 template, section order, CSS classes |
| Stylesheet | `tools/template/style.css` | All design decisions — single source of truth |
| Fonts | `tools/template/fonts/` | Source Serif 4 TTFs (4 weights, vendored) |

---

## content.json Schema

```json
{
  "title":             "Full report title — appears on cover and running header",
  "title_short":       "Short title for running header (≤50 chars)",
  "author":            "Author name (currently blank — not rendered on cover)",
  "date":              "Month YYYY",
  "contact_email":     "coltonboxell@gmail.com",
  "executive_summary": "<p>HTML content...</p>",
  "key_takeaways":     ["Takeaway one.", "Takeaway two.", "..."],
  "body":              "<h2>1. Section Title</h2><p>HTML content...</p>",
  "methodology":       "<p>HTML content...</p>",
  "references":        ["Author, A. (YYYY). Title. Journal. https://doi.org/..."]
}
```

---

## Brand Palette

| Variable | Hex | Usage |
|---|---|---|
| `--tarrytown-green` | `#415752` | Headers, callout bg, table header bg, body text |
| `--swiss-coffee` | `#EEECE1` | Page bg, cover top, callout text |
| `--oak` | `#D0A67D` | Oak bar on cover, takeaway border, links |
| `--brass` | `#B5A642` | Series marker, pull quote text/border, disclosure border |
| `--row-even` | `#E8E2D3` | Table even rows (flattened — no rgba) |
| `--row-border` | `#C8CCC8` | Table cell borders (flattened — no rgba) |
| Running header | `#8A9C98` | Flattened from Tarrytown Green @ 60% |

**Critical rule: no rgba() anywhere in CSS.** WeasyPrint 69 has compositing issues with rgba() in table cells. All colours must be explicit hex.

---

## Fonts

Source Serif 4 — vendored at `tools/template/fonts/`. All four weights required.

| File | Weight | Style |
|---|---|---|
| `SourceSerif4-Regular.ttf` | normal | normal |
| `SourceSerif4-Italic.ttf` | normal | italic |
| `SourceSerif4-Bold.ttf` | bold | normal |
| `SourceSerif4-BoldItalic.ttf` | bold | italic |

**Font vendoring is non-negotiable.** WeasyPrint silently substitutes on missing fonts with no error. Never rely on OS-installed fonts.

---

## Cover Page Structure

```
┌─────────────────────────────────────┐
│ .cover__top (flex: 2, Swiss Coffee) │
│   .cover__series  ← Brass uppercase │
│   .cover__title   ← 52pt bold TG   │
├─────────────────────────────────────┤  ← 6px Oak bar
│ .cover__bottom (flex: 1, TG green)  │
│   .cover__subtitle                  │
│   .cover__date                      │
└─────────────────────────────────────┘
```

- No author name on cover
- No running header on cover page (separate `@page cover` rule with `margin: 0`)
- Series marker: "AI + Society Series" in Brass, uppercase, 9pt

---

## Section Order

1. Cover (`.cover`)
2. About This Report — AI disclosure (`.disclosure`, page-break-before)
3. Executive Summary (page-break-before)
4. Key Takeaways (`.takeaways` list)
5. Body sections (page-break-before; sequential numbered H2s)
6. Methodology Note (page-break-before)
7. References (`.references`, page-break-before)

**Section numbering must be sequential with no gaps.** Run a sequential audit before every render.

---

## CSS Components

### Callout Box (`.callout`)
Inverted — Tarrytown Green background, Swiss Coffee text, Oak for `<strong>`.
Use for definitions, key terms, and framing statements.

```html
<div class="callout">
  <p><strong>Term:</strong> Definition here.</p>
</div>
```

### Pull Quote (`.pull-quote`)
17pt italic Brass text, white-card background (`#F5F2E8`), 6px Brass left border.
Screenshot-engineered — primary LinkedIn social asset. Every report should contain 2–3.
Choose text that is quotable, specific, and counterintuitive. Avoid hedged language.

```html
<div class="pull-quote">
  "The quote text here."
  <cite>— Source attribution</cite>
</div>
```

### Takeaway List (`.takeaways`)
Oak left border, flattened Oak tint background. One item per buyer-facing insight.
Each takeaway should open with a bold lead phrase.

```html
<ul class="takeaways">
  <li><strong>Bold lead.</strong> Explanatory sentence.</li>
</ul>
```

### Tables
Tarrytown Green header row (Swiss Coffee text). Alternating rows with `--row-even`.
All colours explicit hex — no rgba(). 10pt body, `border-collapse: collapse`.

### Disclosure Box (`.disclosure`)
Swiss Coffee background, 4px Brass left border, 10pt. Used only on page 2 (About This Report).
AI disclosure text is mandatory in every report — see `report.html.jinja2` for canonical wording.

---

## Running Header

Format: `{title_short} — {page_number}` | 8pt | colour `#8A9C98` | top-center
Suppressed on cover page via `@page cover { @top-center { content: none; } }`.

---

## Prose Quality Gate — Stop Slop

**When producing or reviewing any wording that goes into a PDF (body, executive summary, key takeaways, methodology, callouts, pull quotes), run the `/stop-slop` skill before finalising.**

Skill installed at: `~/.claude/skills/stop-slop/`

### What it catches
- Throat-clearing openers ("Here's the thing:", "It turns out")
- Emphasis crutches ("Full stop.", "Let that sink in.")
- All adverbs (-ly words, "really", "just", "actually")
- Binary contrast formulas ("Not X. It's Y." → state Y directly)
- Passive voice (find the actor, make them the subject)
- False agency (inanimate things doing human verbs)
- Dramatic fragmentation (staccato sentence stacking)
- Vague declaratives ("The implications are significant" → name the specific implication)
- Em dashes (remove; use commas or periods)
- Wh- sentence starters (restructure to lead with subject or verb)

### Scoring threshold
Rate prose 1–10 across: Directness, Rhythm, Trust, Authenticity, Density.
**Below 35/50: revise before rendering.**

### Application scope
- Executive summary — full pass
- Key takeaways — full pass (each item individually)
- Body section prose — full pass per section
- Callout boxes — brief check (these are short; flag any throat-clearing)
- Pull quotes — **heightened scrutiny**: if a pull quote sounds like a pull quote, it fails. Rewrite for specificity.
- Methodology note — light pass (functional prose acceptable)
- References — not in scope

---

## Render Checklist (Pre-Publication)

- [ ] All section numbers sequential, no gaps
- [ ] `/stop-slop` pass completed on all prose fields
- [ ] Pull quotes scored and confirmed screenshot-worthy
- [ ] Font rendering verified against known-good sample
- [ ] No rgba() values in CSS
- [ ] AI disclosure present on page 2 with correct contact email
- [ ] 25+ references verified against source (or count confirmed by James)
- [ ] File size checked (target <100KB; flag if larger)
- [ ] PDF opened in viewer and all pages spot-checked
