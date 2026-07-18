# Design — Credential Exam Banks (CS50/CS50P, AWS Dev, LFCS, AWS SAA) + Dashboard Integration

**Date:** 2026-07-17
**Status:** Approved (design), pending spec review
**Origin:** Extends the `credential_stack_agentic_20260715.md` roadmap — adds drillable practice banks for the software/systems credential layers, integrated into the existing dashboard study space.

## Goal

Add five new authored exam banks to `workspace/education/` and integrate them with the Mercurial dashboard: study-space drills (automatic), weekly auto-drill (cert banks), and credential-roadmap links (mapped milestones only).

**Done when:**
- Five new banks exist with starter content, each passing the structure tests and the wordiness guard (≤35%).
- Each bank appears in `/api/education/banks` and is drillable in `StudySpace.tsx`.
- The three cert banks are wired into `exam_drill.sh` and generate weekly adaptive exams.
- `lfcs`/`aws_saa` (and backfilled `network_plus`/`security_plus`/`red_seal_309a`) roadmap milestones link to their bank, surfaced in `CareerPanel.tsx`.
- `python3 -m pytest tests/ -q` is green.

## Non-goals

- Not authoring full-length banks (starter depth ~5/section; expand later via the existing authoring path).
- Not adding `aws_developer`, `cs50`, or `cs50p` as ROADMAP.yaml milestones — the advisory classifies them as portfolio/learning, not scheduled credentials. They live in study space only.
- No new agents, SOUL/GOALS, or manifest registration — banks are content inside the existing education workspace.

## Section 1 — Bank content & structure

Five directories under `workspace/education/`, each `test_bank.json` in the existing schema
(`sections` = dict of `{ name: { weight, questions[] } }`; each question `{ id, type, points, question, options{a..}, answer, explanation }`). All questions `multiple_choice` (drillable in StudySpace, which filters to MC). Starter depth ~5/section.

| Bank dir | Sections (weight) | ID prefix | ~Qs | Weight basis |
|---|---|---|---|---|
| `cs50` | c_basics, functions_scope, arrays_strings, algorithms, memory_pointers, data_structures, cli_fileio (equal) | `csb_` | ~35 | No official exam; equal weights |
| `cs50p` | python_basics, loops_iteration, functions_exceptions, data_structures, oop_classes, libraries_regex_tests (equal) | `pyb_` | ~30 | No official exam; equal weights |
| `aws_developer` | Development w/ AWS (32), Security (26), Deployment (24), Troubleshooting & Optimization (18) | `dva_` | ~24 | DVA-C02 official domains |
| `lfcs` | Essential Commands (25), Operation of Running Systems (20), User/Group Mgmt (10), Networking (12), Service Config (20), Storage (13) | `lfc_` | ~30 | **Provisional** — verify vs Linux Foundation guide |
| `aws_saa` | Design Secure (30), Resilient (26), High-Performing (24), Cost-Optimized (20) | `saa_` | ~24 | SAA-C03 official domains |

Each bank's `metadata`: `version`, `course`, `exam_version` (with a verification note/date), `total_questions`, `last_updated`, and `provisional_weights: true` for `lfcs`. `pdf_to_section` is `{}` (authored, no PDF extraction).

`lfcs/README.md`: short note (mirroring `red_seal/README.md`) that domain weights are provisional and must be recalibrated against the current Linux Foundation LFCS domain breakdown before heavy drilling.

Authoring rules (from `red_seal/README.md`): ≥3 MC per section, no "all of the above" as the answer, every explanation states the reasoning, and **balanced option lengths** so the correct answer is not the wordiest (enforced by the guard).

## Section 2 — Dashboard integration

**2a. Study-space drills (no code change).** New dirs surface via `getEduBanks()` (`agentic-bridge.mjs:276`, scans `EDU_ROOT` for any `test_bank.json`). `StudySpace.tsx` renders `banks.map(...)`. SR state auto-creates at `education/results/<bank>_sr_state.json` (`EDU_SR_DIR`, `agentic-bridge.mjs:51`) on first `/api/education/review`. Verification: hit `/api/education/banks` and confirm all five appear.

**2b. Weekly auto-drill.** Edit `workspace/scripts/exam_drill.sh` (agent `education.drill`, Sat 08:00) to add three `generate` calls: `aws_developer` (25q), `lfcs` (25q), `aws_saa` (25q), each `--adaptive`, idempotent per ISO week (existing manifest-exists guard). `cs50`/`cs50p` are intentionally excluded (course study, not timed cert prep; keeps the Saturday run at 5 PDFs). This is a deliberate, user-authorized edit to an agent script.

**2c. Credential-roadmap link.** Add optional `bank:` field to milestones that map to a bank: `lfcs` → `lfcs`, `aws_saa` → `aws_saa`, and backfill `network_plus` → `network_plus`, `security_plus` → `security_plus`, `red_seal_309a` → `red_seal`. `roadmap_status.py` `_brief()` passes `bank` through (additive; required-field validation unchanged). `agentic-bridge.mjs` `/api/career/roadmap` already returns the engine's JSON. `CareerPanel.tsx` renders a "drill" link to the study space for milestones carrying a `bank`. `aws_developer`/`cs50`/`cs50p` have no milestone → no roadmap link (by design).

## Section 3 — Testing

- Add the five bank ids to `BANKS` in `tests/test_exam_engine.py` → wordiness guard + `ge.load_bank` coverage apply automatically.
- Add a parametrized structure test over the five new banks: each section ≥5 questions, `answer in options`, non-empty `explanation`, section count matches the design.
- Verify `generate_exam.py --bank <each>` yields a weighted exam with the expected section breakdown.
- Confirm `/api/education/banks` lists all five (bridge smoke check).
- `python3 -m pytest tests/ -q` green before commit.

## Risks / open items

- **LFCS weights are provisional** — flagged in metadata + README; not a blocker for drilling, but drill weighting is approximate until verified.
- **AWS domain weights** are from published exam guides (DVA-C02 / SAA-C03); `exam_version` records the verification date so drift is visible.
- **Weekly PDF volume** — 5 PDFs/Saturday after this change; if it grows further, revisit with a rotation instead of adding more per-week generates.

## Out-of-scope follow-ups

- Expanding any starter bank toward full exam length.
- Adding `aws_developer` as a scheduled roadmap milestone (only if the user later decides to pursue it as a credential).
