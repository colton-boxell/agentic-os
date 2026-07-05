# Risk Engine — Learnings Log

*Agent: Risk Engine | Initialized: 2026-06-14*

---

## How This Log Works

Entries track risk events, parameter tuning decisions, and observed failure modes.

**Event types:** `DRAWDOWN_BREACH` | `PARAMETER_CHANGE` | `INTEGRATION_GAP` | `POSITIVE`

**Rule lifecycle:** `Proposed` → `Under Review` → `Approved (3 instances)` → `Integrated into SOUL.md`
Bypass: `DRAWDOWN_BREACH` over hard stop threshold integrates on single instance.

---

## Active Observations

### OBS-001 — performance.py not called from strategy.py exit logic
*Date: 2026-06-14 | Type: INTEGRATION_GAP*

Trade P&L is computed inside strategy.py but not written to `performance_log.csv`. The Risk Engine has no visibility into trade outcomes. Drawdown and Sharpe calculations cannot function until this bridge exists.

**Proposed rule:** strategy.py must call performance.py (or a shared log function) on every trade exit. The risk engine is blind without it.

**Status:** Approved — log_trade() added to performance.py and wired into strategy.py exit logic on 2026-06-14. P&L is placeholder (0.0) until cost basis tracking is added (future enhancement).

---

## Integrated Rules

*None yet. Engine initialized 2026-06-14.*

---

## Drawdown Event Log

| Date | Capital | Peak | Drawdown% | Action Taken |
|---|---|---|---|---|
| — | — | — | — | No drawdown events yet |

---

## Parameter Change Log

| Date | Parameter | Old Value | New Value | Reason |
|---|---|---|---|---|
| — | — | — | — | No parameter changes yet |
