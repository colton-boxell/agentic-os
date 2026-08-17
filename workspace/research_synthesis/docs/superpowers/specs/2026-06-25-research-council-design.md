# Research Council — Design Spec

**Date:** 2026-06-25  
**Project:** research_synthesis  
**Status:** Approved  
**Output:** `tools/council.py`

---

## Overview

A facilitated round-table function where all 6 research agents convene as an executive council to deliberate on the next commercial PDF. The council runs in two rounds (questions, then briefs), produces a full meeting transcript, and synthesizes a partial `content.json` — executive summary, key takeaways, and section outline — ready to hand off to body writing.

---

## Architecture

```
topic_seed (CLI arg)
    │
    ├─ Round 1 (Questions) ──────────────────────────────────────
    │   Victoria → Marcus → Sophia → Alex → James → Dana
    │   Each agent reads topic + SOUL.md → raises 1-2 domain questions
    │   All questions collected into shared questions_block
    │
    ├─ Round 2 (Briefs) ─────────────────────────────────────────
    │   Victoria → Marcus → Sophia → Alex → James → Dana
    │   Each agent reads topic + questions_block + SOUL.md
    │   → delivers 150-250 word domain brief
    │   Victoria: opens meeting with a framing sentence
    │   James: appends PASS / CONDITIONAL / HOLD quality verdict
    │
    └─ Synthesis (Opus 4.8) ──────────────────────────────────────
        Reads full transcript + content_strategy.md (style authority)
        Produces: executive_summary, key_takeaways, section_outline
        Written as brief.json — partial content.json
```

**Output directory:** `product/council_YYYY-MM-DD_<topic-slug>/`
- `transcript.md` — full meeting record
- `brief.json` — partial content.json (exec summary + takeaways + outline)
- `metadata.json` — topic, models used, timestamps, James's quality verdict

---

## Agent Registry

Loaded dynamically from `system/manifest.json` at startup. No hardcoded agent data.

```python
@dataclass
class CouncilAgent:
    id: str        # e.g. "engineering.editor"
    name: str      # "James Okafor"
    role: str      # "Product & Content Advisor"
    model: str     # resolved from MODEL_ASSIGNMENTS
    soul_path: Path
    soul_text: str # loaded once at startup

MODEL_ASSIGNMENTS = {
    'research.victoria': 'claude-opus-4-8',   # strategic positioning — high-stakes judgment
    'research.marcus':   'claude-opus-4-8',   # financial viability — multi-variable reasoning
    'engineering.editor':    'claude-opus-4-8',   # quality gate — must catch depth failures
    'research.sophia':   'claude-sonnet-4-6', # distribution angles — creative fluency
    'sales.social':     'claude-sonnet-4-6', # hook lines + post formats — speed + punch
    'research.dana':     'claude-sonnet-4-6', # production checklist — structured output
}
```

Meeting order (both rounds): Victoria → Marcus → Sophia → Alex → James → Dana

---

## Prompting

### Round 1 — Questions

**System (all agents):**
> You are {name}, {role}. You are attending a research council meeting to evaluate a proposed PDF topic for the AI + Society Series. Raise 1–2 specific questions about this topic from your domain perspective. Be direct. No preamble. Return only your questions, one per line.

Plus: agent's full `SOUL.md` appended to system context.

**User:** the topic seed string.

### Round 2 — Briefs

**System (all agents):**
> You are {name}, {role}. The council has raised the following questions. Deliver your domain brief on this topic in 150–250 words. Lead with your strongest point. Address the questions raised where relevant. No preamble.

Plus: agent's full `SOUL.md` appended to system context.

**User:** topic seed + formatted `questions_block` (all Round 1 questions, attributed by agent name).

**Victoria (additional):** prepend a single framing sentence that opens the meeting before her brief.

**James (additional):** append `Quality verdict: PASS | CONDITIONAL | HOLD — [one-sentence reason]` after his brief.

### Synthesis

**System:**
> You are synthesizing an executive research council meeting into a structured brief. Follow the voice and commercial framing rules in the attached content strategy exactly.

Content of `content_strategy.md` appended to system context.

**User:** full transcript (all 12 turns rendered as attributed markdown).

**Output:** JSON object with keys:
- `executive_summary` — 250–350 words, HTML string, matches `render_pdf.py` schema
- `key_takeaways` — list of 5–8 strings, buyer-facing language
- `section_outline` — list of `{title: str, scope: str}` objects (one sentence each)

---

## Data Flow

```
council.py "topic seed"
  │
  ├─ load_agents()       reads manifest.json + 6 × SOUL.md
  ├─ run_round1()        6 sequential API calls → questions_block
  ├─ run_round2()        6 sequential API calls → briefs_transcript
  ├─ synthesize()        1 Opus call → validated brief dict
  └─ write_output()      creates dated product/ subdirectory, writes 3 files
```

Total API calls per council run: 13 (6 + 6 + 1).

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Agent API failure (5xx, timeout) | Turn recorded as error in transcript; meeting continues |
| Synthesis failure | `transcript.md` written first; `brief.json` skipped; raw response saved as `brief_raw.txt` |
| Missing SOUL.md | Caught at `load_agents()` startup; script exits with agent name in error message |
| Malformed synthesis JSON | Validated against required keys before write; raw response saved on failure |
| API timeout / 529 overload | One automatic retry with 5s backoff; 4xx errors surface immediately |

---

## CLI

```bash
# Run a council session
python3 tools/council.py "AI agents in healthcare: organizational adoption barriers"

# Dry run — prints all prompts without calling the API
python3 tools/council.py "..." --dry-run

# Show council roster and model assignments
python3 tools/council.py --list-agents
```

---

## File Location

`/opt/data/agentic-os-root/workspace/research_synthesis/tools/council.py`

Sits alongside the existing `render_pdf.py`. No new dependencies beyond `anthropic` (already in use by `research_abstract.py`).

---

## What This Does Not Cover

- Body section writing (James executes this separately after reviewing `brief.json`)
- Scheduling or Vera integration (council is human-triggered, not automated)
- Multi-topic comparison (one topic per council run)
- Persistent agent memory updates from council output (future work)
