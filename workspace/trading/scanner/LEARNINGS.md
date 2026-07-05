# Discovery Engine — Learnings Log

*Agent: Discovery Engine | Initialized: 2026-06-14*

---

## How This Log Works

Entries are created when scanner output produces pairs that fail live validation, or when scan parameters produce systematically better or worse results.

**Event types:** `SCAN_FAILURE` | `PARAMETER_ISSUE` | `SYMBOL_ISSUE` | `POSITIVE`

**Rule lifecycle:** `Proposed` → `Under Review` → `Approved (3 instances)` → `Integrated into SOUL.md`
Bypass: SCAN_FAILURE (pairs confirmed broken within 2 days of scan) integrates on single instance.

---

## Active Observations

### OBS-001 — 500-day lookback / 60-day live window mismatch
*Date: 2026-06-14 | Type: PARAMETER_ISSUE*

Scanner at 500-day lookback found 77 cointegrated pairs. Quant Engine live validation at 60 days shows most of these pairs with p>0.4 — structurally cointegrated but not in the current regime.

**Proposed rule:** Run scanner at 90-day lookback as primary output. Keep 500-day as secondary reference. Pairs should appear in both windows to qualify.

**Status:** Approved — fix applied 2026-06-14. Scanner now uses 90-day lookback to align with strategy's 60-day evaluation window.

*Note: This rule is considered integrated.*

---

## Integrated Rules

*None yet. Engine initialized 2026-06-14.*

---

## Scan History

| Date | Lookback | Pairs Found | Pairs in JSON | Notes |
|---|---|---|---|---|
| 2026-06-14 | 500d | 77 | 15 | First scan. Live validation shows low hit rate. |
