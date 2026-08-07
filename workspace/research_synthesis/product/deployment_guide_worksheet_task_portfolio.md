# Task Portfolio Worksheet
### Companion asset to *The Algorithmic Deployment Guide*, §2 — Role Redesign

**AI disclosure:** This worksheet template was prepared with AI assistance (Claude, Anthropic), built on the task-allocation design rule in Fügener, Walzner & Gupta (2026, *Management Science* 72(1), 538–557) and Fügener et al. (2022, *Information Systems Research* 33(2), 678–696).

---

## How to use this worksheet

List every task in the role or workflow you're redesigning. For each one, judge two things: can the AI do the whole task on its own (between-task complementarity), or does it only do well on parts of the task where a human's judgment and the AI's output are close in quality (within-task complementarity)? That judgment sorts the task into one of three categories.

Don't sort by job title or department — sort by task. The same role usually contains tasks that belong in all three categories.

**The three categories**

- **Full AI delegation** — the task is fully replaceable. AI performance matches or exceeds human performance on the whole task, end to end. Hand it over.
- **Shared / negotiated delegation** — AI and human performance are close on this task, but neither is clearly better alone. This is where augmentation value lives — the AI does not get automatic authority, and the human does not either. The split has to be designed, not assumed.
- **Human-only** — AI performance lags badly on this task (data too sparse, stakes too high for current error rates, judgment calls the model has no basis for). Leave it with the person, for now — revisit as AI capability changes.

**One design caution carried from the research base:** don't let the person doing the task decide their own category, task by task, in the moment. People are bad judges of their own capability relative to the AI's, and default to over- or under-delegating under real-time pressure. Sort the categories in advance, as a design exercise, before the workflow runs live.

---

## Worksheet

| Task | Current AI performance vs. human (better / similar / worse) | Delegation category | Rationale |
|---|---|---|---|
| *e.g., First-pass draft response to routine customer inquiry* | *Similar* | *Shared / negotiated* | *AI drafts, human reviews and edits before send — quality converges but tone/context judgment still needed* |
| | | | |
| | | | |
| | | | |
| | | | |
| | | | |
| | | | |
| | | | |

---

## After sorting

- **Full AI delegation tasks** feed directly into vendor/tooling decisions (see Guide §3).
- **Shared/negotiated tasks** are where your performance-measurement design matters most (see Guide §4) — this is the category where capability expansion, not just throughput, needs tracking.
- **Human-only tasks** are not permanent. Revisit this worksheet on a fixed cadence (quarterly is a reasonable default) as AI capability on those tasks changes — Raisch & Krakowski (2021) note that automation and augmentation interact over time, so this sort is not a one-time exercise.

*This worksheet does not tell you how to negotiate the shared-delegation split with affected workers, or how any resulting productivity gains should flow back to them — see Guide §5 for that.*
