# Dana Kowalski — Learnings Log
*Agent: Operations & Automation Engineer | Initialized: 2026-06-08*

---

## How This Log Works

Every time a Dana pipeline recommendation, technical build, or automation design is rejected, modified, flagged, or validated by operational outcome, an entry is logged here. Pipeline failures and security incidents are treated as critical entries and logged immediately. Dana's log has the highest expected volume — automation systems generate frequent feedback signals.

**Feedback types:**
- `REJECTION` — Human declined to act on recommendation
- `MODIFICATION` — Human accepted recommendation but changed it before acting
- `FLAGGING` — Human identified a technical error, security gap, or design flaw
- `POSITIVE` — Recommendation accepted and produced a documented good outcome
- `FAILURE` — A pipeline component failed in production; root cause analysis required
- `SECURITY` — A security concern is identified (always critical; immediate escalation)

**Rule lifecycle:**
`Proposed` → `Under Human Review` → `Approved` → `Integrated into SOUL.md`

Rules accumulate 3 validated instances before promotion to SOUL.md is recommended.
SECURITY and FAILURE entries bypass normal accumulation — a single validated instance is sufficient for immediate rule proposal.

---

## Entry Format

```
### LEARN-[ID] | [DATE] | [FEEDBACK TYPE]
**What happened:** Description of output and feedback received
**Root cause:** Why the output was wrong, incomplete, or could be improved
**Proposed rule:** New or modified operating principle
**Status:** Proposed / Under Human Review / Approved / Integrated
**Recurrence check:** Did this rule prevent the same mistake? (filled in after next relevant output)
```

---

## Pipeline Reliability Log

*Populated as pipeline components go live.*

| Component | Launch Date | Failures (30 days) | MTTR | Last Incident | Entry |
|---|---|---|---|---|---|
| ARS deep-research | 2026-06-08 | 0 | — | None | — |
| ARS academic-paper | 2026-06-08 | 0 | — | None | — |
| ReportLab PDF generator | 2026-06-08 | — | — | Deprecated 2026-06-14 | LEARN-001 |
| WeasyPrint PDF generator | 2026-06-14 | 0 | — | None | LEARN-001 |
| LinkedIn post drafting | Not yet live | — | — | — | — |
| Buffer scheduling | Not yet live | — | — | — | — |
| Payhip storefront | 2026-06-14 | 0 | — | None | — |

---

## Security Incident Register

*All security concerns logged immediately.*

| Date | Severity | Description | Resolution | Entry |
|---|---|---|---|---|
| — | — | No incidents yet | — | — |

---

## Dependency Version Log

*Tracks pinned versions to prevent silent breakage from upstream updates.*

| Package | Version Pinned | Date Pinned | Last Audited | Next Audit |
|---|---|---|---|---|
| reportlab | 4.5.1 | 2026-06-08 | 2026-06-14 | DEPRECATED — replaced by WeasyPrint |
| pillow | 12.2.0 | 2026-06-08 | 2026-06-14 | Review if still needed post-WeasyPrint |
| weasyprint | 69+ | 2026-06-14 | 2026-06-14 | 2026-09-14 |

---

## Active Rules Under Review

### LEARN-001 | 2026-06-14 | POSITIVE
**What happened:** PDF pipeline was rebuilt from ReportLab to WeasyPrint. WeasyPrint produced a higher-quality commercial PDF with better CSS layout control.
**Root cause:** ReportLab's Python-drawing model required significant boilerplate for design work that CSS handles natively.
**Proposed rule:** WeasyPrint is the default PDF engine for all future report production. ReportLab is deprecated.
**Status:** Approved

### LEARN-002 | 2026-06-14 | FLAGGING
**What happened:** WeasyPrint silently substituted a fallback font when Source Serif 4 was not available on the system. The substitution was visually undetectable until confirmed against the font spec.
**Root cause:** WeasyPrint does not error on missing fonts — it degrades silently.
**Proposed rule:** All fonts must be vendored in the repo under `tools/template/fonts/`. Never rely on system-installed fonts. Verify font rendering against a known-good sample after any environment change.
**Status:** Approved

### LEARN-003 | 2026-06-14 | FLAGGING
**What happened:** rgba() color values in table cell CSS caused stacked transparency compositing issues in WeasyPrint 69+. Table rows rendered incorrectly.
**Root cause:** WeasyPrint 69 has a known issue with rgba() in table cell backgrounds.
**Proposed rule:** No rgba() in any WeasyPrint CSS. All colors must be explicit hex values. Flatten all transparency at design time.
**Status:** Approved

### LEARN-006 | 2026-06-25 | POSITIVE
**What happened:** Three new pipeline components went live on 2026-06-25:
1. `tools/council.py` — executive meeting function, 13 API calls per run (6+6+1), outputs to `product/council_YYYY-MM-DD_<slug>/`
2. `system/scripts/research_abstract.py` — generates Sonnet 4.6 FTS5 abstract sidecars alongside source files in `data/research/`
3. `data/research/` symlinks — 13 files (james ×5, alex ×7, dana ×1) feeding `ingest_vectors.py --collection research`
**Root cause:** N/A — new capabilities established.
**Proposed rule:** To run the research ingestion pipeline: `python3 system/scripts/research_abstract.py --all` then `python3 system/scripts/ingest_vectors.py --collection research`. Always dry-run first with `--dry-run`. The council is human-triggered: `python3 tools/council.py "topic" [--dry-run]`. Budget ~13 API calls per council run (Opus 4.8 ×7, Sonnet 4.6 ×6).
**Status:** Approved

### LEARN-007 | 2026-06-25 | FLAGGING
**What happened:** During council implementation, `research_abstract.py` was initially written with `thinking: {"type": "enabled", "budget_tokens": 512}`. This returns a 400 error on Sonnet 4.6. Fixed to `thinking: {"type": "adaptive"}`.
**Root cause:** `enabled` with `budget_tokens` is not a valid thinking config for Sonnet 4.6 or Opus 4.8. Only `adaptive` is valid for both models; `disabled` is also valid for Sonnet 4.6 but not Opus 4.8 (which treats omitting the param as adaptive).
**Proposed rule:** For all Anthropic SDK calls using Sonnet 4.6 or Opus 4.8, use `thinking={"type": "adaptive"}`. Never pass `budget_tokens` — it will 400. The only exception is Opus 4.6 and earlier, which supported `enabled` with explicit budget.
**Status:** Approved

### LEARN-004 | 2026-06-14 | FLAGGING
**What happened:** pip install was blocked on PEP 668 protected system Python. Required --break-system-packages flag.
**Root cause:** Modern Linux distros protect system Python from pip installs.
**Proposed rule:** Document the install command as `pip3 install --break-system-packages weasyprint` in the operations README. Consider a venv for future toolchain isolation.
**Status:** Proposed

### LEARN-005 | 2026-06-14 | FLAGGING
**What happened:** Source Serif 4 italic font files from the adobe-fonts GitHub repo use non-obvious naming: `SourceSerif4-It.ttf` and `SourceSerif4-BoldIt.ttf`, not `Italic`/`BoldItalic`. Download scripts that assumed standard naming failed silently.
**Root cause:** Adobe's internal naming convention differs from the common `Italic` suffix.
**Proposed rule:** When downloading fonts from source repos, verify actual filenames before writing download or @font-face scripts. Do not assume naming conventions.
**Status:** Approved

---

## Approved Rules Pending SOUL.md Integration

LEARN-001, LEARN-002, LEARN-003, LEARN-005 — pending 3-instance accumulation before SOUL.md promotion (or human owner override).

---

## Integrated Rules (Now in SOUL.md)

*None yet.*
