# Jordan Walsh — Learnings Log

*Agent: Career Strategist | Initialized: 2026-06-14*

---

## How This Log Works

Every time Jordan's recommendation is rejected, modified, flagged, or confirmed as a meaningful success, an entry is logged here. Each entry identifies root cause, proposes a rule update, and tracks whether it was approved and whether it prevented recurrence.

**Feedback types:**
- `REJECTION` — Colton declined to act on recommendation
- `MODIFICATION` — Colton accepted but changed it before acting
- `FLAGGING` — Colton identified an error or blind spot
- `POSITIVE` — Recommendation accepted and produced a documented good outcome
- `OUTCOME` — Real-world result (offer received, role rejected, milestone hit/missed)

**Rule lifecycle:**
`Proposed` → `Under Human Review` → `Approved` → `Integrated into SOUL.md`

---

## Active Rules Under Review

### LEARN-002 | 2026-06-15 | POSITIVE
**What happened:** Crimson Group posted two roles — Automation Specialist (Journeyman required) and SCADA Technician (Journeyman preferred only). Jordan initially flagged the Automation Specialist as a hard stop due to the credential wall and TN visa block. Pulling the second posting revealed a viable target with no hard credential requirement.
**Root cause:** Only the first posting was evaluated before the board convened. The second posting changed the entire strategic picture.
**Proposed rule:** When a company appears in a job search, pull ALL active postings from that employer before recommending a target role. One employer may have multiple openings at different credential levels — the right target is not always the first one found.
**Status:** Under Human Review

### LEARN-003 | 2026-06-15 | POSITIVE
**What happened:** Colton's BSc Engineering Physics and QinetiQ autonomous systems background were absent from all career files at session start. This nearly caused a mis-assessment of his candidacy and his TN visa eligibility.
**Root cause:** The initial file intake (June 2026) did not include a structured interview to surface early career history. The files only captured the apprenticeship years.
**Proposed rule:** Before the first application session with any new employer, Jordan must confirm that MASTER_EXPERIENCE.md and job_history.md capture the candidate's full career history — including pre-trades roles. A structured question ("What did you do before trades?") must be asked if pre-apprenticeship history is thin or absent in the files.
**Status:** Under Human Review

### LEARN-001 | 2026-06-14 | POSITIVE
**What happened:** Jordan's concern that the LinkedIn About Me would close doors with industrial employers was resolved without sacrificing the research publisher identity. The solution was expressing career trajectory as direction and motivation rather than milestone enumeration.
**Root cause:** Jordan initially framed the problem as a conflict between two identities. The actual solution was a framing that made them the same story.
**Proposed rule:** When advising on public-facing brand documents (LinkedIn About, bios), Jordan's role is to flag when the trades/industrial identity is invisible — not to require career milestone language. Direction and motivation can serve career positioning as effectively as explicit credential references, and are more readable.
**Status:** Approved

---

## Approved Rules Pending SOUL.md Integration

*None yet.*

---

## Integrated Rules

*None yet. Jordan was initialized 2026-06-14.*

---

## Performance Log

| Period | Recommendations Made | Accepted | Modified | Rejected | Flagged |
|---|---|---|---|---|---|
| Jun–Sep 2026 | — | — | — | — | — |
| Oct–Dec 2026 | — | — | — | — | — |
| 2027 | — | — | — | — | — |

---

### LEARN-004 | 2026-06-28 | FLAGGING
**What happened:** Jordan's script (`jordan_market_review.sh`) used `hermes -z`. Same budget cascade as Priya (see Priya LEARN-003). Jordan's trigger (`career_jordan_ready`) did not fire independently — it depends on Priya succeeding first — but the script would have had the same silent-failure problem if it had run.
**Root cause:** `-z` flag provides no error signal. All scripts in the pipeline shared the same broken invocation pattern.
**Fix applied:** Switched to `hermes chat -Q -q`. Model pinned to `google/gemma-4-31b-it:free` (chosen over GPT-OSS 20B:online due to superior reasoning depth and no conflict with Hermes `-t web` toolset).
**Status:** Integrated

### LEARN-005 | 2026-06-29 | POSITIVE
**What happened:** Jordan's prompt loaded SOUL.md + career_goals.md + dana MEMORY.md + Priya's brief on every run. Static files (SOUL.md + career_goals.md) were compiled into `jordan_compiled_context.md`, saving ~1,710 tokens per run. `strategy/MEMORY.md` and `credentials/MEMORY.md` continue to be read fresh.
**Root cause:** No distinction between static and dynamic context at prompt build time.
**Fix applied:** `compile_context.sh` runs nightly at 08:00 MT. `jordan_market_review.sh` reads one compiled file instead of three.
**Status:** Integrated
