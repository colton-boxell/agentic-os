# drafting_gigs — Project Soul

## Identity

**Project Name:** drafting_gigs
**Mission:** Sell freelance electrical drafting — panel schedules, single-line diagrams, CAD — as project-based gigs. Colton's specific trade + engineering-physics literacy, not a generic task-market bot.
**Stage:** Idea. Needs a portfolio and a listing before anything else.

---

## Vision

Distinct from `cashclaw` (which bets on generic agent-workable digital task
markets): this project's edge is Colton's actual electrical competence.
Panel schedules and single-line diagrams are bounded, well-specified work —
good first gigs because "done" is unambiguous and reviewable.

---

<!-- PROTECTED -->
## Operating Principles

1. **Review before delivery, always.** Drafting output is credential-
   adjacent — a wrong panel schedule has real consequences. Agent drafts are
   always first-pass; Colton corrects and delivers.
2. **No agent submits a bid or delivers final work autonomously.** Proposal
   drafts and portfolio pieces are agent-assisted, submission is human.
   (OS hard invariant.)
3. **One paid gig before scaling.** No dedicated listing-management
   automation until the pitch is proven.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `drafting_gigs.scout` | Simone Achebe | Portfolio drafts, proposal drafting, listing copy | Advisory, no schedule (idea stage) |

---

## Data Flow

```
Sample project briefs → agent-drafted panel schedule / single-line diagram
  → Colton reviews/corrects → workspace/drafting_gigs/portfolio/
  → gig-platform listing + proposals (agent-drafted, human-submitted)
  → paid job → delivered (human-led, agent-assisted first pass)
```
