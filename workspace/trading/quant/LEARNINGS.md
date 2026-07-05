# Quant Engine — Learnings Log

*Agent: Quant Engine | Initialized: 2026-06-14*

---

## How This Log Works

Entries are created when a signal fires incorrectly, a trade loses money for a diagnosable reason, or a parameter proves systematically wrong or right.

**Event types:** `DRAWDOWN_BREACH` | `VETO_MISS` | `FALSE_SIGNAL` | `PARAMETER_ISSUE` | `POSITIVE`

**Rule lifecycle:** `Proposed` → `Under Review` → `Approved (3 instances)` → `Integrated into SOUL.md`
Bypass: DRAWDOWN_BREACH integrates on single confirmed instance.

---

## Active Observations

### OBS-001 — Scanner/strategy lookback mismatch
*Date: 2026-06-14 | Type: PARAMETER_ISSUE*

Scanner finds pairs at 500-day lookback. Strategy validates at 60 days. Most scanner pairs show p>0.5 in live 60-day validation — they are long-run cointegrated but not in the current regime.

**Hypothesis:** Re-running scanner at 90 days would produce pairs that remain cointegrated in the 60-day live window, reducing the dead-pair count.

**Status:** Proposed — needs 3 confirmed instances before SOUL.md integration.
**Instances:** 1/3

---

## Approved Rules Pending Integration

*None yet.*

---

## Integrated Rules

*None yet. Engine initialized 2026-06-14.*

---

## Trade Log

| Date | Pair | Direction | Entry Z | Exit Z | P&L | Notes |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | No trades yet |
