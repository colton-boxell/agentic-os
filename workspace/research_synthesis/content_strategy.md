# Content Strategy — research_synthesis
*Approved: 2026-06-14 | Content Strategy Meeting*

---

## 1. Brand Voice & Tone

**Register:** Authoritative & conversational.

**The persona:** A rigorous synthesis engine that has read the sources so you don't have to — and isn't afraid to say what the evidence actually means.

### Rules

- **Machine voice, always — no first person, on any surface, including Payhip.** Every product this practice publishes — daily, weekly, monthly, and the Payhip papers — is machine-generated end to end. No human byline, no "I read the papers so you don't have to." First person claims a human wrote it, which is dissonant once the reader realizes it didn't, and on a paid product it's not a tone problem, it's an accuracy problem. Use direct, unhedged assertions instead ("The evidence is clear:" not "I've found that...") — opinionated and specific, just not first-person. **Inverted 2026-09-20:** this rule previously carved out an exception mandating first person for Payhip papers, on the theory that a human author increased trust. It didn't — the copy claimed verification labor ("every citation is human-verified," "the judgment and the argument are mine") that the ARS pipeline does not perform. The honest differentiator is the source corpus, not an author: daily/weekly synthesize the current record (news, releases, primary sources); the monthly synthesizes the peer-reviewed literature into one sustained argument. Say that instead of claiming a human. (Originally flagged 2026-08-22 after the first daily post shipped with "I've been reading..." language — same underlying problem, now fixed everywhere rather than just on the site.)
- **Opinionated, backed by sources.** State the implication, not just the finding. "This means most organizations are investing in the wrong thing" is better than "organizations vary in their approaches."
- **Specific over vague.** Name the research. Name the number. "25 peer-reviewed sources" beats "a body of literature."
- **No hedging.** Don't qualify claims that the sources support. Qualify only where the evidence is genuinely mixed — and say so explicitly.
- **No corporate language.** No "leverage," "synergize," "operationalize," or "stakeholders." Plain English at a professional reading level.
- **The opening always answers:** "What is actually true here that most people don't know or act on?"

### Voice Anti-Patterns (do not use)

| Wrong | Right |
|---|---|
| "Research suggests that..." | "The evidence is clear:" |
| "It could be argued that..." | "The data shows:" |
| "Organizations may want to consider..." | "If you're not doing X, you're leaving value on the table." |
| "This paper explores the intersection of..." | "Here's what separates organizations that capture AI value from those that don't." |

---

## 2. LinkedIn Post Format

**Standard format:** Text-only. No images, no carousels (except optional carousel on PDF launch week).

### Post Structure

```
[HOOK LINE — one sentence, stops the scroll]

[TENSION LINE — one sentence, opens the question]

[BLANK LINE]

[3–5 INSIGHT LINES — one idea per line, short, no bullets or with bullets]

[BLANK LINE]

[CLOSING CTA — earns the click to first comment]

[BLANK LINE — do not include link in post body]
```

### Hook Patterns (in order of effectiveness)

1. **Contrarian finding:** "The research says X. Most companies are doing Y."
2. **Surprising stat:** "Only 23% of AI implementations deliver measurable value in year one."
3. **Reframe the question:** "Everyone's asking 'how do we implement AI?' The research says that's the wrong question."
4. **Specific claim:** "There are four factors that predict whether an AI investment pays off. Technical capability is not one of them."

### First Comment

One sentence introducing the resource, then the Payhip link on a new line. No hashtags in the first comment.

**Template:**
```
Full synthesis here — 25 sources, 8,000 words, $27:
[PAYHIP LINK]
```

### Hashtags

3–5 hashtags, placed at the end of the post body (not first comment).
Standard tags: `#AI` `#ArtificialIntelligence` `#Leadership` `#FutureOfWork` `#Research`
Rotate topic-specific tags per post.

### Posting Cadence

- Months 1–3: 1x/week
- Months 4–5: ramp to 3x/week
- All posts reviewed and approved by human owner before scheduling to Buffer

### Link Strategy

External links (Payhip, storefront) belong in the **first comment only**, not the post body. LinkedIn suppresses reach on posts with external links by 40–60%.

---

## 3. PDF Design Template

**Aesthetic:** Bold & designed. The cover makes a visual statement. The interior is clean and readable.

### Cover Page Spec

| Element | Spec |
|---|---|
| Background | Tarrytown Green `#415752` |
| Title | All-caps, bold display font, large (48–60pt), Swiss Coffee `#EEECE1` |
| Subtitle | "A Research Synthesis" — smaller (18pt), Swiss Coffee `#EEECE1`, lighter weight |
| Accent bar | Oak `#D0A67D` horizontal bar separating title from subtitle |
| Author name | Bottom left, Swiss Coffee `#EEECE1`, regular weight |
| Date | Bottom right, Swiss Coffee `#EEECE1`, regular weight |
| Series marker | Top left corner, small — "AI + Society Series" in Brass `#B5A642` |

**Brand color palette (locked 2026-06-14):**

| Role | Color | Hex |
|---|---|---|
| Cover background / body text | Tarrytown Green | `#415752` |
| Cover typography / page background | Swiss Coffee | `#EEECE1` |
| Primary accent (bars, section headers, callout borders) | Oak | `#D0A67D` |
| Secondary accent (pull quotes, highlights, featured callouts) | Brass | `#B5A642` |

### Interior Page Spec

| Element | Spec |
|---|---|
| Background | Swiss Coffee `#EEECE1` |
| Body font | Readable serif (Georgia, Libre Baskerville) at 11–12pt, Tarrytown Green `#415752` |
| Section headers | Oak `#D0A67D`, bold, 16pt |
| Running header | Title (abbreviated) + page number, small, Tarrytown Green `#415752` at 60% opacity |
| Margins | 1.25" all sides — generous, not cramped |
| Callout boxes | Swiss Coffee background, Oak `#D0A67D` left border, 10pt font |
| Pull quotes / featured stats | Brass `#B5A642` left border or highlight |
| Citations | Footnotes preferred; APA 7.0 format |

### Standard Section Order

```
1. Cover page
2. About This Report (AI disclosure — see below)
3. Executive Summary (250–350 words)
4. Key Takeaways (5–8 bullets, buyer-facing language)
5. Main body (synthesized research, section-per-theme)
6. Methodology Note (brief — sources, search strategy, AI tool disclosure)
7. References (full APA 7.0 list)
```

### Opening Hook (Page 3 or first body page)

The first paragraph of the Executive Summary must answer: **"What will I be able to do differently after reading this?"** within 30 seconds of reading. This is the commercial value statement. It is not an academic abstract.

**Template:**
```
If you are [job role / situation], this synthesis answers [specific question].
The evidence from [N] peer-reviewed sources points to [key finding].
Here is what that means for [decision / action the buyer cares about].
```

---

## 4. AI Disclosure Standard

**Placement:** Page 2 (inside cover), titled "About This Report."

**Standard language (approved):**

> **About This Report**
>
> This research synthesis was produced using AI-assisted research and writing tools. All cited sources have been verified for accuracy and authenticity by a human reviewer.
>
> Citations are included throughout. No source is fabricated or inferred. If you identify a citation error, contact [owner email].

This block is a required element in every published PDF. James Okafor flags any product submitted for review that is missing it.

---

## 5. Product Quality Gate

Before any PDF is listed on Payhip, James runs a structured review against four criteria:

| Criterion | Minimum Standard |
|---|---|
| Intellectual depth | Synthesizes and interprets sources — does not merely summarize |
| Commercial framing | First page answers "why should I pay $27 for this?" within 30 seconds |
| Structural clarity | Professional reader can navigate without friction |
| Differentiation | Offers something not easily found for free |

Score of "pass" required on all four before listing.

---

## 6. What This Unlocks

| Now unblocked | Owner |
|---|---|
| PDF design template build | Dana |
| Commercial repackaging of prototype PDFs | James |
| First 3 LinkedIn post drafts | Sophia |
| LinkedIn post drafting workflow | Dana |
