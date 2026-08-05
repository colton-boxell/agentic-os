# redseal_course — Project Soul

## Identity

**Project Name:** redseal_course
**Mission:** Sell the Red Seal IP (309A) question bank and weakness-tracking system Colton is already building for his own exam — byproduct monetization, not new content creation.
**Stage:** Idea. Waits on Colton's own exam prep (via the `exam-generator` skill) to produce a question bank worth packaging.

---

## Vision

Colton has to build this question bank anyway to pass his own exam in Jan
2027. Every other apprentice studying for the same exam has the same gap
this project's brainstorm identified: decent Red Seal prep material is
scarce and what exists is often outdated or provincially mismatched. Ship
the same material Colton studies from — zero incremental content cost.

---

<!-- PROTECTED -->
## Operating Principles

1. **No separate content effort.** This project only packages what the
   `exam-generator` skill already produces for Colton's own study — if it
   requires writing new questions just to sell, that's out of scope.
2. **Colton's own exam comes first.** Never let packaging/selling work
   compete with actual Jan 2027 exam prep time.
3. **No agent sells or supports a customer directly.** Landing page copy
   and packaging are agent-drafted; the actual sale and any support is
   human. (OS hard invariant.)
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `redseal_course.scout` | Felix Amara | Question-bank export, landing page copy | Advisory, no schedule (idea stage) |

---

## Data Flow

```
exam-generator skill output (Colton's own study question bank)
  → export/format pass → workspace/redseal_course/product/
  → landing page (Payhip, same pattern as cto_new)
  → Colton posts/sells → outcome logged
```
