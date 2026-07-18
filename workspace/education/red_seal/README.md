# Red Seal IP bank — Construction Electrician (309A / NOC 72200)

Starter question bank for the January 2027 Red Seal interprovincial exam.
16 sections spanning all four AIT periods, 5 authored questions each (80 total).

## Weight provenance

Verified against red-seal.ca on 2026-07-12:

- The Red Seal Construction Electrician exam has ~100 four-option multiple-choice
  questions, up to 4 hours, 70% to pass.
- Confirmed per-MWA counts: MWA A (common occupational skills) = 11 questions,
  MWA B (generating/distribution/service systems) = 28, MWA E
  (signalling/communication) = 10.
- The full per-MWA table was not retrievable, so section weights in
  `test_bank.json` are **provisional** (`metadata.provisional_weights: true`).
  Recalibrate them against the official exam breakdown at
  https://www.red-seal.ca/eng/trades/51_construction_electrician/.2x.1m_cs.shtml
  and the RSOS self-assessment guide before heavy drilling begins.

Note: the trade code is **309A** (Ontario) / NOC 72200 — 306A is the Plumber trade.

## Question schema

Same schema as the Period 3 bank plus two informational fields the generator
ignores: `period` (1–4) and `cec_refs` (list of CEC section strings).

```json
{
 "id": "gb_001",
 "type": "multiple_choice",
 "points": 1,
 "period": 3,
 "cec_refs": ["Section 10"],
 "question": "Under CEC Section 10, the primary purpose of bonding non-current-carrying metal parts is to:",
 "options": {
  "a": "provide a low-impedance fault-current path so protective devices operate",
  "b": "reduce voltage drop on branch circuits",
  "c": "eliminate the need for an equipment grounding conductor",
  "d": "improve power factor at the service"
 },
 "answer": "a",
 "explanation": "Bonding creates a continuous low-impedance path so a fault raises current enough to trip the overcurrent device quickly (CEC Section 10)."
}
```

## Authoring rules

- ID = section slug prefix + `_NNN` (e.g. `gb_006`).
- Per section: at least 3 `multiple_choice`, at most 1 `true_false`;
  `calculation` type ONLY where the answer is degree-1 homogeneous in every
  number appearing in the question text (the randomizer scales all numbers by
  one factor — ratios like I = V/R break under scaling; write those as
  `multiple_choice` and spell non-scalable values as words).
- No "all of the above" as the correct answer.
- Balance option lengths: the correct answer must not be the obviously wordiest.
  Trim justification out of correct answers and write distractors that are
  comparably specific, so length is not a tell. The
  `test_correct_answer_not_systematically_wordiest` guard enforces this per bank
  (ceiling 35%, chance ~25%).
- Every explanation cites the governing rule or shows the arithmetic.
- CEC questions test the concept, not memorized table values that vary by edition.

## Expansion procedure

1. Author a batch following the rules above; append to the section's
   `questions` list.
2. Run `python3 -m pytest tests/ -q -k red_seal` from `workspace/education/`.
3. Bump `metadata.total_questions` and `metadata.last_updated`.
