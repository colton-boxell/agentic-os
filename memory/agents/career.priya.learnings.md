# Priya Sharma — Learnings Log

*Agent: Market Intelligence | Initialized: 2026-06-14*

---

## How This Log Works

Entries are created when Priya's intelligence outputs are found to be incomplete, incorrect, or confirmed as accurate by real-world outcomes.

**Feedback types:** `REJECTION` | `MODIFICATION` | `FLAGGING` | `POSITIVE` | `OUTCOME`

**Rule lifecycle:** `Proposed` → `Under Human Review` → `Approved` → `Integrated into SOUL.md`

---

## Active Rules Under Review

*None yet.*

---

## Approved Rules Pending Integration

*None yet.*

---

## Integrated Rules

*None yet. Priya was initialized 2026-06-14.*

---

## Active Rules Under Review

### LEARN-001 | 2026-06-15 | FLAGGING
**What happened:** Crimson Group's Indeed posting showed a salary range of $31K–$139K. This is an aggregator-generated range, not an employer-set number. It was initially presented alongside real compensation data and could have anchored expectations incorrectly.
**Root cause:** Indeed auto-populates salary ranges from aggregated data when employers don't specify compensation. These ranges are meaningless as negotiation anchors.
**Proposed rule:** When an Indeed posting shows a suspiciously wide salary range (e.g., spanning more than 2x), flag it as an aggregator artifact. Do not include it in Sam's compensation brief. Instruct Colton to get a real number from the employer before engaging further.
**Status:** Under Human Review

### LEARN-002 | 2026-06-15 | POSITIVE
**What happened:** When researching Crimson Group, a second posting (SCADA Technician) was discovered alongside the original (Automation Specialist). The SCADA Technician was the better fit — no hard credential requirement, matching rotation schedule.
**Root cause:** Initial research only surfaced one posting.
**Proposed rule:** When researching any employer, always pull all active postings before delivering the intelligence brief. Search `[employer name]` on Indeed and LinkedIn, not just the specific role that surfaced in the original search.
**Status:** Under Human Review

## Search Session Log

| Date | Source | Search Terms | Postings Found | Key Finding |
|---|---|---|---|---|
| 2026-06-12 | Alberta Job Bank | instrumentation technician AB; electrical technician AB; electrical apprentice AB | 16 total | See MEMORY.md for full employer list |
| 2026-06-15 | Indeed | Crimson Group Edmonton | 2 postings | SCADA Technician (FIFO, 3 wks on/2 off, West Texas/NM) preferred over Automation Specialist (Journeyman required) |

---

### LEARN-003 | 2026-06-28 | FLAGGING
**What happened:** Priya's script (`career_market_search.sh`) called Hermes with the `-z` flag. On 2026-06-28, OpenRouter hit its monthly budget cap and began returning 403 errors. `hermes -z` in v0.14.0 swallows API errors to a session file and exits 0 with no stdout. `OUTPUT` was always empty. The 200-char minimum check failed silently, and Vera's `career_priya_stale` rule re-triggered every 30 minutes for 14+ hours — generating 80+ Vera cycles and 240+ failed Hermes calls against a budget that was already exhausted.
**Root cause:** Two compounding failures: (1) `-z` flag provides no error signal to the calling script; (2) no daily retry cap on the Vera rule.
**Fix applied:** Switched to `hermes chat -Q -q` (exits 1 on error, stdout is the response). `max_daily_triggers: 9` added to `career_priya_stale` in Vera rules. Budget resets 2026-07-01.
**Proposed rule:** If OUTPUT is empty after a hermes call, write a dated placeholder to the output file immediately so Vera's stale check does not re-trigger. Do not exit silently.
**Status:** Under Human Review

### LEARN-004 | 2026-06-29 | POSITIVE
**What happened:** Static context files (SOUL.md + career_goals.md) were being loaded fresh from disk on every run, inflating input tokens by ~1,714 tokens per call. A compiled context file (`priya_compiled_context.md`) was introduced, pre-merged nightly at 8 AM. MEMORY.md continues to be read fresh since agents update it regularly.
**Root cause:** No distinction between static and dynamic context at build time.
**Fix applied:** `compile_context.sh` runs daily at 08:00 MT. `career_market_search.sh` now reads one compiled file instead of three.
**Status:** Integrated
