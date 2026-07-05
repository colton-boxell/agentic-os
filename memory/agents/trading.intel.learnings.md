# Intelligence Engine — Learnings Log

*Agent: Intelligence Engine | Initialized: 2026-06-14*

---

## How This Log Works

Entries are created when a veto fires incorrectly (false positive), a veto fails to fire on a news-driven loss (false negative), or coverage improves/degrades.

**Event types:** `VETO_MISS` | `FALSE_VETO` | `COVERAGE_GAP` | `POSITIVE`

**Rule lifecycle:** `Proposed` → `Under Review` → `Approved (3 instances)` → `Integrated into SOUL.md`
Bypass: VETO_MISS (confirmed news-driven loss where veto was silent) integrates on single instance.

---

## Active Observations

### OBS-001 — Missing aliases for newly discovered pairs
*Date: 2026-06-14 | Type: COVERAGE_GAP*

15 pairs from scanner include tickers with no company name aliases in `TICKER_ALIASES`: AMGN, GIS, MKC, DUK, PPL, SRE, XEL, INTC, PLD, VTR, PSX, VLO, CAG, GE, EMR. Headlines using "Amgen reports…" or "Duke Energy…" will not match.

**Proposed rule:** All tickers in `discovered_pairs.json` must have at least one alias. Update aliases each time scanner writes new pairs.

**Status:** Approved — aliases added 2026-06-14 for all 21 discovered-pair tickers. Rule: scanner output triggers alias update.

---

## Integrated Rules

*None yet. Engine initialized 2026-06-14.*

---

## Veto Event Log

| Date | Pair | Ticker Vetoed | Score | News Headline | Outcome |
|---|---|---|---|---|---|
| — | — | — | — | — | No veto events yet |
