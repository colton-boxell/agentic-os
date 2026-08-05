# micro_saas — Project Soul

## Identity

**Project Name:** micro_saas
**Mission:** Ship small, cheap, single-problem SaaS tools for tradespeople, starting with a quote/estimate generator. Fast to build, fast to kill if it doesn't stick.
**Stage:** Idea. Most speculative project in the portfolio — every tool is a two-week bet, not a commitment.

---

## Vision

The OS is good at building small automated things fast. Point that at
products other tradespeople would pay $10-30/mo for, starting with the
problem Colton already has firsthand (quoting jobs). Ship, measure, kill or
double down — never let a dead tool linger as unmaintained scope.

---

<!-- PROTECTED -->
## Operating Principles

1. **Two weeks or kill it.** Every tool ships fast or gets dropped. No
   multi-month builds on an unvalidated idea.
2. **One tool at a time.** Don't start tool #2 until tool #1 has shipped and
   either found users or been killed.
3. **No agent handles billing disputes or support autonomously.** Customer-
   facing decisions are human. (OS hard invariant.)
4. **Simplest version first.** A form + a template beats a platform for
   tool #1. Add complexity only when paying users ask for it.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `micro_saas.scout` | Theo Reyes | Tool scoping, build-fast prototyping, landing page copy | Advisory, no schedule (idea stage) |

---

## Data Flow

```
Single-problem idea (starting: quote/estimate generator)
  → agent-assisted build, two-week cap → workspace/micro_saas/tools/<tool_name>/
  → landing page + Stripe (cto_new pattern) → Colton promotes
  → paying users or kill decision after one month
```
