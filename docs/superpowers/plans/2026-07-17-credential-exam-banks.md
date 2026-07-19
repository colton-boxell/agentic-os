# Credential Exam Banks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add five authored credential exam banks (cs50, cs50p, aws_developer, lfcs, aws_saa) to `workspace/education/` and integrate them with the Mercurial dashboard (study space auto-discovery, weekly auto-drill for cert banks, roadmap-milestone links).

**Architecture:** Each bank is a directory containing `test_bank.json` in the existing schema; the engine and dashboard already auto-discover any directory with that file, so study-space integration is free. Weekly drilling is a shell edit; roadmap linking is an additive YAML field surfaced through the existing `roadmap_status.py` → `/api/career/roadmap` → `CareerPanel.tsx` chain.

**Tech Stack:** Python 3 (test bank JSON + pytest), Bash (`exam_drill.sh`), Node/Express bridge (read-only, no change needed for discovery), React/TypeScript (`CareerPanel.tsx`), YAML (`ROADMAP.yaml`).

## Global Constraints

- All questions are `type: "multiple_choice"` with options `a`–`d`, `points: 1` (StudySpace drills MC only).
- Every question: `answer` must be a key in `options`; `explanation` non-empty and states the reasoning.
- Authoring rules (from `red_seal/README.md`): ≥3 MC per section (all MC here), no "all of the above" as the correct answer, **balanced option lengths** — the correct answer must not be the wordiest (enforced by `test_correct_answer_not_systematically_wordiest`, ceiling 35%).
- Starter depth: ≥5 questions per section.
- `metadata` per bank: `version`, `course`, `exam_version` (with verification date), `total_questions`, `last_updated: "2026-07-17"`; `pdf_to_section: {}`. Add `provisional_weights: true` only for `lfcs`.
- Run `python3 -m pytest tests/ -q` from `workspace/education/` after each bank; must be green before commit.
- Timezone America/Edmonton; new shell follows `system/scripts/lib/common.sh` conventions (already sourced by `exam_drill.sh`).
- Do NOT add `aws_developer`, `cs50`, or `cs50p` as ROADMAP.yaml milestones (advisory: portfolio/learning, not scheduled credentials).

---

## File Structure

- Create: `workspace/education/cs50/test_bank.json` — CS50x core bank (7 sections)
- Create: `workspace/education/cs50p/test_bank.json` — CS50 Python bank (6 sections)
- Create: `workspace/education/aws_developer/test_bank.json` — DVA-C02 bank (4 domains)
- Create: `workspace/education/lfcs/test_bank.json` — LFCS bank (6 domains, provisional weights)
- Create: `workspace/education/lfcs/README.md` — provisional-weights note
- Create: `workspace/education/aws_saa/test_bank.json` — SAA-C03 bank (4 domains)
- Modify: `workspace/education/tests/test_exam_engine.py` — add banks to `BANKS`, add parametrized structure test
- Modify: `workspace/scripts/exam_drill.sh` — three cert-bank generate calls
- Modify: `workspace/career/credentials/ROADMAP.yaml` — `bank:` field on 5 milestones
- Modify: `workspace/career/scripts/roadmap_status.py:52` — `_brief()` passes `bank` through
- Modify: `workspace/career/scripts/tests/test_roadmap_status.py` — assert `bank` passthrough
- Modify: `workspace/mercurial_dashboard/src/state/store.ts` — `studyBank` UI-slice field
- Modify: `workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx` — `bank` field + drill button
- Modify: `workspace/mercurial_dashboard/src/components/study/StudySpace.tsx` — consume `studyBank`

Each bank is authored to satisfy the parametrized structure test and the wordiness guard — those tests are the executable acceptance spec for question content.

---

### Task 1: cs50 bank + test scaffold

**Files:**
- Create: `workspace/education/cs50/test_bank.json`
- Modify: `workspace/education/tests/test_exam_engine.py`

**Interfaces:**
- Produces: bank dir `cs50` with 7 sections; test constant `EXPECTED_SECTIONS` (dict, bank id → section count) and `test_new_credential_bank_structure` consumed by Tasks 2–5.

Sections (equal `weight: 1`, no official exam), ID prefix `csb_`, ≥5 MC each:
`c_basics`, `functions_scope`, `arrays_strings`, `algorithms`, `memory_pointers`, `data_structures`, `cli_fileio`.

- [x] **Step 1: Author `cs50/test_bank.json`**

Exact shape (metadata verbatim; author ≥5 questions per section following Global Constraints):

```json
{
  "metadata": {
    "version": "1.0",
    "course": "Harvard CS50x — Introduction to Computer Science",
    "exam_version": "CS50x 2025 curriculum (no formal exam; topical sections, verified 2026-07-17)",
    "total_questions": 35,
    "last_updated": "2026-07-17"
  },
  "pdf_to_section": {},
  "sections": {
    "c_basics": { "weight": 1, "pdf_files": [], "status": "available", "questions": [
      {
        "id": "csb_001", "type": "multiple_choice", "points": 1,
        "question": "In C, which format specifier prints a signed integer with printf?",
        "options": { "a": "%c", "b": "%i or %d", "c": "%s", "d": "%f" },
        "answer": "b",
        "explanation": "%d (or %i) prints a signed decimal int; %c is a char, %s a string, %f a float."
      }
    ] },
    "functions_scope": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] },
    "arrays_strings": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] },
    "algorithms": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] },
    "memory_pointers": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] },
    "data_structures": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] },
    "cli_fileio": { "weight": 1, "pdf_files": [], "status": "available", "questions": [] }
  }
}
```

Fill every section with ≥5 MC questions (`csb_002` …). Vary option lengths so the correct answer is not consistently longest.

- [x] **Step 2: Add the test scaffold to `tests/test_exam_engine.py`**

Append after the existing `WORDIEST_TELL_CEILING` guard block:

```python
# New authored credential banks: bank id -> expected section count.
EXPECTED_SECTIONS = {
    "cs50": 7,
}


@pytest.mark.parametrize("bank_dir", list(EXPECTED_SECTIONS))
def test_new_credential_bank_structure(bank_dir):
    bank = ge.load_bank(str(EDU / bank_dir))
    secs = bank["sections"]
    assert len(secs) == EXPECTED_SECTIONS[bank_dir], f"{bank_dir} section count"
    for name, sec in secs.items():
        assert len(sec["questions"]) >= 5, f"{bank_dir}/{name} under-seeded"
        for q in sec["questions"]:
            assert q["type"] == "multiple_choice", f"{q['id']} not MC"
            assert q["answer"] in q["options"], f"{q['id']} answer not an option"
            assert q["explanation"], f"{q['id']} missing explanation"
```

Also extend the existing `BANKS` list (line ~167) to include the new bank:

```python
BANKS = ["3rd_period_electrical", "red_seal", "network_plus", "security_plus", "cs50"]
```

- [x] **Step 3: Run tests**

Run: `cd workspace/education && python3 -m pytest tests/ -q`
Expected: PASS (new `test_new_credential_bank_structure[cs50]` and `test_correct_answer_not_systematically_wordiest[cs50]` green).

- [x] **Step 4: Verify weighted generation**

Run: `python3 generate_exam.py --bank cs50 -n 14 --name "CS50 Check" --seed 1`
Expected: `Questions: 14` with a 7-section breakdown printed. Then delete the artifact: `rm -f cs50/exams/CS50_Check_*`

- [x] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/education/cs50/test_bank.json workspace/education/tests/test_exam_engine.py
git commit -m "feat(education): CS50x starter bank + credential-bank structure test"
```

---

### Task 2: cs50p bank

**Files:**
- Create: `workspace/education/cs50p/test_bank.json`
- Modify: `workspace/education/tests/test_exam_engine.py`

**Interfaces:**
- Consumes: `EXPECTED_SECTIONS`, `BANKS`, `test_new_credential_bank_structure` from Task 1.

Sections (equal `weight: 1`), ID prefix `pyb_`, ≥5 MC each:
`python_basics`, `loops_iteration`, `functions_exceptions`, `data_structures`, `oop_classes`, `libraries_regex_tests`.

- [x] **Step 1: Author `cs50p/test_bank.json`**

Same shape as Task 1; `metadata.course` = `"Harvard CS50P — Introduction to Programming with Python"`, `exam_version` = `"CS50P 2025 curriculum (no formal exam; topical sections, verified 2026-07-17)"`, `total_questions` = 30, 6 sections above. Example first question:

```json
{
  "id": "pyb_001", "type": "multiple_choice", "points": 1,
  "question": "What does the Python expression len(\"CS50\") evaluate to?",
  "options": { "a": "3", "b": "4", "c": "5", "d": "an error, len needs a list" },
  "answer": "b",
  "explanation": "len() returns the number of characters in the string; \"CS50\" has four."
}
```

- [x] **Step 2: Register the bank in the tests**

In `tests/test_exam_engine.py`, add `"cs50p": 6,` to `EXPECTED_SECTIONS` and `"cs50p"` to `BANKS`.

- [x] **Step 3: Run tests**

Run: `python3 -m pytest tests/ -q`
Expected: PASS (`[cs50p]` variants green).

- [x] **Step 4: Verify generation**

Run: `python3 generate_exam.py --bank cs50p -n 12 --name "CS50P Check" --seed 1` then `rm -f cs50p/exams/CS50P_Check_*`
Expected: `Questions: 12`, 6-section breakdown.

- [x] **Step 5: Commit**

```bash
git add workspace/education/cs50p/test_bank.json workspace/education/tests/test_exam_engine.py
git commit -m "feat(education): CS50P Python starter bank"
```

---

### Task 3: aws_developer bank (DVA-C02)

**Files:**
- Create: `workspace/education/aws_developer/test_bank.json`
- Modify: `workspace/education/tests/test_exam_engine.py`

Sections (official DVA-C02 domain weights), ID prefix `dva_`, ≥6 MC each:
`Development with AWS Services` (weight 32), `Security` (26), `Deployment` (24), `Troubleshooting and Optimization` (18).

- [x] **Step 1: Author `aws_developer/test_bank.json`**

`metadata.course` = `"AWS Certified Developer – Associate (DVA-C02)"`, `exam_version` = `"DVA-C02 (domains verified against AWS exam guide 2026-07-17)"`, `total_questions` = 24. Example:

```json
{
  "id": "dva_001", "type": "multiple_choice", "points": 1,
  "question": "Which AWS service runs code without provisioning or managing servers, billed per request and compute time?",
  "options": { "a": "Amazon EC2", "b": "AWS Lambda", "c": "Amazon ECS on EC2", "d": "AWS Batch" },
  "answer": "b",
  "explanation": "Lambda is serverless: you deploy functions and pay per invocation and duration, with no server management."
}
```

Section keys in the JSON use the exact strings above (spaces allowed, matching red_seal/network_plus section-name style).

- [x] **Step 2: Register the bank in the tests**

Add `"aws_developer": 4,` to `EXPECTED_SECTIONS` and `"aws_developer"` to `BANKS`.

- [x] **Step 3: Run tests**

Run: `python3 -m pytest tests/ -q`
Expected: PASS.

- [x] **Step 4: Verify weighted generation**

Run: `python3 generate_exam.py --bank aws_developer -n 20 --name "DVA Check" --seed 1` then `rm -f aws_developer/exams/DVA_Check_*`
Expected: 20 questions, "Development with AWS Services" gets the largest share (weight 32).

- [x] **Step 5: Commit**

```bash
git add workspace/education/aws_developer/test_bank.json workspace/education/tests/test_exam_engine.py
git commit -m "feat(education): AWS Certified Developer (DVA-C02) starter bank"
```

---

### Task 4: lfcs bank (+ README, provisional weights)

**Files:**
- Create: `workspace/education/lfcs/test_bank.json`
- Create: `workspace/education/lfcs/README.md`
- Modify: `workspace/education/tests/test_exam_engine.py`

Sections (provisional weights), ID prefix `lfc_`, ≥5 MC each:
`Essential Commands` (25), `Operation of Running Systems` (20), `User and Group Management` (10), `Networking` (12), `Service Configuration` (20), `Storage Management` (13).

- [x] **Step 1: Author `lfcs/test_bank.json`**

`metadata.course` = `"Linux Foundation Certified Sysadmin (LFCS)"`, `exam_version` = `"LFCS (domain weights PROVISIONAL — verify vs Linux Foundation guide; recorded 2026-07-17)"`, `provisional_weights: true`, `total_questions` = 30. Example:

```json
{
  "id": "lfc_001", "type": "multiple_choice", "points": 1,
  "question": "Which command changes a file's permission bits using octal notation?",
  "options": { "a": "chown 755 file", "b": "chmod 755 file", "c": "chgrp 755 file", "d": "umask 755 file" },
  "answer": "b",
  "explanation": "chmod sets permission bits; 755 is rwx for owner and r-x for group and others. chown changes ownership, not mode."
}
```

- [x] **Step 2: Write `lfcs/README.md`**

```markdown
# LFCS bank — Linux Foundation Certified Sysadmin

Starter question bank for LFCS. Six domains, ~5 authored questions each.

## Weight provenance

Domain weights in `test_bank.json` are **PROVISIONAL** (`metadata.provisional_weights: true`).
They follow the commonly cited LFCS domain split (Essential Commands 25,
Operation of Running Systems 20, User/Group Management 10, Networking 12,
Service Configuration 20, Storage Management 13) but were not confirmed against
the live exam guide. Recalibrate against the current Linux Foundation LFCS
domain breakdown before heavy drilling.

## Authoring

Same schema and rules as `red_seal/README.md` (all multiple_choice, balanced
option lengths, explanation states the reasoning). Bump `metadata.total_questions`
and `last_updated` when adding questions.
```

- [x] **Step 3: Register the bank in the tests**

Add `"lfcs": 6,` to `EXPECTED_SECTIONS` and `"lfcs"` to `BANKS`.

- [x] **Step 4: Run tests**

Run: `python3 -m pytest tests/ -q`
Expected: PASS.

- [x] **Step 5: Verify weighted generation**

Run: `python3 generate_exam.py --bank lfcs -n 20 --name "LFCS Check" --seed 1` then `rm -f lfcs/exams/LFCS_Check_*`
Expected: 20 questions, "Essential Commands" largest share.

- [x] **Step 6: Commit**

```bash
git add workspace/education/lfcs/test_bank.json workspace/education/lfcs/README.md workspace/education/tests/test_exam_engine.py
git commit -m "feat(education): LFCS starter bank (provisional weights) + README"
```

---

### Task 5: aws_saa bank (SAA-C03)

**Files:**
- Create: `workspace/education/aws_saa/test_bank.json`
- Modify: `workspace/education/tests/test_exam_engine.py`

Sections (official SAA-C03 domain weights), ID prefix `saa_`, ≥6 MC each:
`Design Secure Architectures` (30), `Design Resilient Architectures` (26), `Design High-Performing Architectures` (24), `Design Cost-Optimized Architectures` (20).

- [x] **Step 1: Author `aws_saa/test_bank.json`**

`metadata.course` = `"AWS Certified Solutions Architect – Associate (SAA-C03)"`, `exam_version` = `"SAA-C03 (domains verified against AWS exam guide 2026-07-17)"`, `total_questions` = 24. Example:

```json
{
  "id": "saa_001", "type": "multiple_choice", "points": 1,
  "question": "Which storage service is best for a durable, highly available object store accessed over HTTPS?",
  "options": { "a": "Amazon EBS", "b": "Amazon S3", "c": "Instance store", "d": "Amazon FSx for Lustre" },
  "answer": "b",
  "explanation": "S3 is object storage with 11 9s of durability, accessed via HTTPS APIs; EBS and instance store are block volumes attached to EC2."
}
```

- [x] **Step 2: Register the bank in the tests**

Add `"aws_saa": 4,` to `EXPECTED_SECTIONS` and `"aws_saa"` to `BANKS`.

- [x] **Step 3: Run tests**

Run: `python3 -m pytest tests/ -q`
Expected: PASS. `BANKS` now has all nine banks; `EXPECTED_SECTIONS` has all five new banks.

- [x] **Step 4: Verify weighted generation**

Run: `python3 generate_exam.py --bank aws_saa -n 20 --name "SAA Check" --seed 1` then `rm -f aws_saa/exams/SAA_Check_*`
Expected: 20 questions, "Design Secure Architectures" largest share.

- [x] **Step 5: Commit**

```bash
git add workspace/education/aws_saa/test_bank.json workspace/education/tests/test_exam_engine.py
git commit -m "feat(education): AWS Solutions Architect Associate (SAA-C03) starter bank"
```

---

### Task 6: Wire cert banks into the weekly auto-drill

**Files:**
- Modify: `workspace/scripts/exam_drill.sh`

- [x] **Step 1: Add three generate calls**

Find the existing two lines:

```bash
generate red_seal 60 "Red Seal Drill ${WEEK}"
generate network_plus 30 "Network Drill ${WEEK}"
```

Replace with:

```bash
generate red_seal 60 "Red Seal Drill ${WEEK}"
generate network_plus 30 "Network Drill ${WEEK}"
generate aws_developer 25 "AWS Developer Drill ${WEEK}"
generate lfcs 25 "LFCS Drill ${WEEK}"
generate aws_saa 25 "AWS SAA Drill ${WEEK}"
```

(cs50 / cs50p are intentionally omitted — study-space only.)

- [x] **Step 2: Syntax check**

Run: `bash -n workspace/scripts/exam_drill.sh`
Expected: no output (exit 0).

- [x] **Step 3: Smoke-test one cert bank through the same path the script uses**

Run: `cd workspace/education && python3 generate_exam.py --bank aws_saa --adaptive -n 25 --name "SAA Drill smoke" --output aws_saa/exams/weekly`
Expected: manifest + PDF written. Then remove: `rm -f aws_saa/exams/weekly/SAA_Drill_smoke_*`

- [x] **Step 4: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/scripts/exam_drill.sh
git commit -m "feat(education): weekly auto-drill for AWS Dev, LFCS, AWS SAA banks"
```

---

### Task 7: Roadmap-milestone bank links (backend)

**Files:**
- Modify: `workspace/career/credentials/ROADMAP.yaml`
- Modify: `workspace/career/scripts/roadmap_status.py:52`
- Modify: `workspace/career/scripts/tests/test_roadmap_status.py`

**Interfaces:**
- Produces: `_brief()` output gains `"bank"` key (string or null), consumed by `CareerPanel.tsx` in Task 8.

- [x] **Step 1: Add `bank:` to the five mapped milestones in `ROADMAP.yaml`**

Add a `bank:` line to each of these milestone blocks (leave all other fields untouched):
- `network_plus` → `bank: network_plus`
- `security_plus` → `bank: security_plus`
- `red_seal_309a` → `bank: red_seal`
- `lfcs` → `bank: lfcs`
- `aws_saa` → `bank: aws_saa`

Example (lfcs block after edit):

```yaml
  - id: lfcs
    name: Linux Foundation Certified Sysadmin (LFCS)
    phase: post_red_seal
    status: pending
    bank: lfcs
    notes: "Formalizes ops layer of agentic-OS work; see credential_stack_agentic_20260715.md. Alt: Linux+"
```

- [x] **Step 2: Write the failing test**

In `workspace/career/scripts/tests/test_roadmap_status.py`, add (the file imports the module as `rs`):

```python
def test_brief_includes_bank_field():
    m = {"id": "lfcs", "name": "LFCS", "phase": "post_red_seal",
         "status": "pending", "bank": "lfcs"}
    assert rs._brief(m)["bank"] == "lfcs"


def test_brief_bank_defaults_none():
    m = {"id": "gold_seal", "name": "Gold Seal", "phase": "x", "status": "pending"}
    assert rs._brief(m)["bank"] is None
```

- [x] **Step 3: Run test to verify it fails**

Run: `cd workspace/career/scripts && python3 -m pytest tests/test_roadmap_status.py -q -k bank`
Expected: FAIL (`KeyError: 'bank'`).

- [x] **Step 4: Add `bank` passthrough to `_brief()`**

In `roadmap_status.py`, add one line inside the returned dict in `_brief` (after `"status"`):

```python
        "bank": m.get("bank"),
```

- [x] **Step 5: Run tests to verify pass**

Run: `python3 -m pytest tests/test_roadmap_status.py -q`
Expected: PASS (all, including the two new ones).

- [x] **Step 6: Verify JSON emission end to end**

Run: `python3 roadmap_status.py --format json | python3 -c "import sys,json; d=json.load(sys.stdin); print([ (m['id'],m.get('bank')) for b in d.values() if isinstance(b,list) for m in b if m.get('bank') ])"`
Expected: prints the five `(id, bank)` pairs (network_plus, security_plus, red_seal_309a, lfcs, aws_saa).

- [x] **Step 7: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/career/credentials/ROADMAP.yaml workspace/career/scripts/roadmap_status.py workspace/career/scripts/tests/test_roadmap_status.py
git commit -m "feat(career): link roadmap milestones to exam banks via bank field"
```

---

### Task 8: Career panel → study space drill link (frontend)

**Files:**
- Modify: `workspace/mercurial_dashboard/src/state/store.ts`
- Modify: `workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx`
- Modify: `workspace/mercurial_dashboard/src/components/study/StudySpace.tsx`

**Interfaces:**
- Consumes: `bank` field on each milestone from `/api/career/roadmap` (Task 7).
- Produces: store `studyBank: string | null` + `setStudyBank`, consumed by StudySpace to pre-select a bank.

Rationale: the study tab is not deep-linkable — `App.tsx` mounts `<StudySpace />` when `centerTab === 'study'` (store-driven), and StudySpace holds its selected bank in local state (`useState('network_plus')`). To make the roadmap link open a specific bank, add a shared `studyBank` to the store: CareerPanel sets it and switches the tab; StudySpace consumes and clears it.

- [x] **Step 1: Add a `studyBank` field to the UI slice in `store.ts`**

In the `UISlice` interface (around line 68, alongside `setCenterTab`), add:

```typescript
  studyBank: string | null;
  setStudyBank: (b: string | null) => void;
```

In the `create<MercurialStore>(...)` initializer (near `setCenterTab: (centerTab) => set({ centerTab }),`), add:

```typescript
  studyBank: null,
  setStudyBank: (studyBank) => set({ studyBank }),
```

- [x] **Step 2: Add `bank` to the `Milestone` type and a drill button in CareerPanel**

In `CareerPanel.tsx`, add to the `type Milestone = { ... }` block (line 3):

```typescript
  bank?: string | null;
```

Add the store import at the top (with the other imports):

```typescript
import { useMercurial } from '../../state/store';
```

Inside the `CareerPanel` component body (near the other hooks), add:

```typescript
  const setCenterTab = useMercurial((s) => s.setCenterTab);
  const setStudyBank = useMercurial((s) => s.setStudyBank);
```

Inside the `{expanded === m.id && ( ... )}` block, after the `{m.notes && ( ... )}` line, add:

```tsx
                        {m.bank && (
                          <button
                            type="button"
                            className="label-mercurial text-arc-400 hover:text-arc-300"
                            onClick={() => {
                              setStudyBank(m.bank!);
                              setCenterTab('study');
                            }}
                          >
                            → drill {m.bank}
                          </button>
                        )}
```

- [x] **Step 3: Consume `studyBank` in StudySpace**

In `StudySpace.tsx`, add the store import at the top:

```typescript
import { useMercurial } from '../../state/store';
```

Inside the component (after the `const [bank, setBank] = useState<string>('network_plus');` line ~51), add:

```typescript
  const studyBank = useMercurial((s) => s.studyBank);
  const setStudyBank = useMercurial((s) => s.setStudyBank);

  useEffect(() => {
    if (studyBank) {
      setBank(studyBank);
      setStudyBank(null);
    }
  }, [studyBank, setStudyBank]);
```

- [x] **Step 4: Type-check**

Run: `cd workspace/mercurial_dashboard && npx tsc --noEmit`
Expected: no errors.

- [x] **Step 5: Commit**

```bash
cd /opt/data/agentic-os-root
git add workspace/mercurial_dashboard/src/state/store.ts workspace/mercurial_dashboard/src/components/career/CareerPanel.tsx workspace/mercurial_dashboard/src/components/study/StudySpace.tsx
git commit -m "feat(dashboard): drill link from roadmap milestone opens its bank in study space"
```

---

### Task 9: Integration verification

**Files:** none (verification only)

- [x] **Step 1: Confirm all five banks are discoverable (mirrors `getEduBanks` in the bridge)**

Run:
```bash
cd /opt/data/agentic-os-root/workspace/education
python3 -c "
import json, os
for b in ['cs50','cs50p','aws_developer','lfcs','aws_saa']:
    d=json.load(open(f'{b}/test_bank.json'))
    m=d['metadata']
    n=sum(len(s['questions']) for s in d['sections'].values())
    assert m.get('course') and m.get('total_questions'), b
    print(f'{b:14} course={m[\"course\"][:40]!r} sections={len(d[\"sections\"])} q={n}')
"
```
Expected: five lines, each with a `course` and question count matching `total_questions`.

- [x] **Step 2: Full education suite**

Run: `python3 -m pytest tests/ -q`
Expected: PASS — all structure tests and wordiness guard green for all nine banks.

- [x] **Step 3: Final roadmap emission check**

Run: `cd /opt/data/agentic-os-root/workspace/career/scripts && python3 -m pytest tests/ -q`
Expected: PASS.

- [x] **Step 4: No stray exam artifacts committed**

Run: `cd /opt/data/agentic-os-root && git status --short workspace/education/ | grep -E 'exams/|Check|smoke' || echo "clean"`
Expected: `clean` (all verification PDFs removed in earlier tasks).

---

## Notes for the executor

- **Question authoring is the bulk of the work.** The structure test and wordiness guard are the acceptance spec — a bank is done when both pass with real, correct, balanced questions. Do not pad with filler; write genuinely correct answers and plausible distractors of comparable length.
- After adding questions, keep `metadata.total_questions` equal to the actual count (the tests don't assert it, but the dashboard displays it and `getEduBanks` reads it).
- Section-name keys may contain spaces (matches existing banks); the ID prefix is per-bank, not per-section.
