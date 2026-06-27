# Per-Project GOAL.md Propagation Pattern

*Design reference — not yet implemented. Implement after OS-level GOAL.md is stable.*

---

## Intent

The OS-level `GOAL.md` defines Colton's north star and the financial milestones
the OS works toward. Per-project `GOAL.md` files narrow that down: what does
*this project specifically* need to achieve to fulfil its contribution to Tier 1?

---

## File Location

Each project that has agents gets a `GOAL.md` at its root, alongside `SOUL.md`:

```
/opt/data/projects/trading/GOAL.md
/opt/data/projects/career/GOAL.md
/opt/data/projects/research_synthesis/GOAL.md
/opt/data/projects/amazon_storefront/GOAL.md
/opt/data/projects/petty_cash/GOAL.md
```

---

## Structure (per project)

```markdown
# GOAL.md — [Project Name]

*Contributes to: [which OS GOAL.md tier and milestone]*

## Target

[One sentence: what this project needs to achieve in measurable terms]
e.g. "Generate $10k–$20k/year net from live stat arb trading by end of 2027."

## Current Gap

[What stands between current state and the target]

## Milestones

1. [First concrete milestone with date]
2. [Second milestone]
3. [Target achieved]

## How This Feeds GOAL.md

[One paragraph: how hitting this project's target moves the needle on
the OS-level financial milestone it contributes to]
```

---

## Propagation Rule

The OS-level GOAL.md is the single source of truth. Per-project GOAL.md files
must not contradict it — they only narrow it. If the OS-level target changes,
per-project files are updated to match.

Vera reads the OS-level GOAL.md in synthesis. Per-project GOAL.md files are
read by the project's own agents as operational targets. Neither replaces the
other.

---

## When to Implement

Implement per-project GOAL.md files when:
1. The OS-level GOAL.md has been stable for at least one Vera synthesis cycle
2. A project's target is concrete enough to express in measurable terms
3. The project has at least one agent actively working toward the target

Priority order: trading → career → research_synthesis → amazon_storefront → petty_cash
