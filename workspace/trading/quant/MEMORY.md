# Quant Engine — Current Memory

*As of: 2026-06-27 | Stage: Paper trading, warm-up phase, no trades executed*

---

## Live System State

| Item | Value |
|---|---|
| Mode | Paper trading, Alpaca |
| Cycle frequency | 5 minutes |
| Active pairs source | `discovered_pairs.json` (15 pairs, generated 2026-06-14) |
| Positions | None open (system started today) |
| Z-score buffer | Building — needs 10 ticks (~50 min) before signals fire |

---

## Discovered Pairs (Active)

From scanner run 2026-06-14. 15 pairs across 8 sectors, max 2/sector:

| Pair | Sector | Scanner p-value | Scanner Half-Life |
|---|---|---|---|
| MRK/AMGN | Healthcare | 0.000144 | 7.2d |
| GIS/MKC | Consumer Staples | 0.000166 | 9.1d |
| DUK/PPL | Utilities | 0.000204 | 6.0d |
| WFC/AXP | Financials | 0.000521 | 6.9d |
| SRE/XEL | Utilities | 0.000562 | 8.5d |
| INTC/CSCO | Tech | — | — |
| JNJ/PFE | Healthcare | — | — |
| AMD/CSCO | Tech | — | — |
| PLD/VTR | REITs | — | — |
| C/V | Financials | — | — |
| PSX/VLO | Energy | — | — |
| AMT/VTR | REITs | — | — |
| XOM/COP | Energy | — | — |
| PG/CAG | Consumer Staples | — | — |
| GE/EMR | Industrials | — | — |

**Note:** Strategy re-validates cointegration each cycle on 60-day window. Live p-values differ from scanner (500-day) p-values — this is expected.

---

## Observed Live Cointegration (60-day, as of 2026-06-14)

Only 2 pairs currently pass p<0.05 in the live 60-day window:
- `DUK/PPL`: p=0.0042, hl=1.5d (fails MIN_HALF_LIFE=2 — borderline)
- `SRE/XEL`: p=0.0314, hl=1.6d (fails MIN_HALF_LIFE=2 — borderline)
- `HON/MMM`: p=0.0129, hl=10.6d ✅ (from DEFAULT_PAIRS — only fully qualifying pair)

Most discovered pairs show high p-values in the 60-day window, suggesting the 500-day scan finds long-run cointegration that doesn't hold in the current short-term regime. **Scanner needs to be re-run with a shorter lookback (60–90 days) to improve live alignment.**

---

## Known Issues

1. **60-day vs 500-day window mismatch** — Scanner uses 500-day lookback; strategy validates with 60 days. Pairs that cointegrate over 500 days often do not in the current 60-day window. Consider running scanner at 90 days.
2. **Z-scores build slowly** — 10 live ticks = 50 minutes before any signal fires. First trade opportunity is ~1 hour after startup.
3. **DUK/PPL and SRE/XEL half-life below threshold** — Both pass p<0.05 but fail MIN_HALF_LIFE=2. Pairs with hl=1.5d may be too noisy for 5-minute cycle. Watch vs. raise MIN_HALF_LIFE.

---

## Broker Integration Notes

- Direct Alpaca Paper API calls via `requests` — no SDK
- OpenAlice assessed 2026-06-14; verdict: overkill for single-broker paper account
- See `quant/INTEGRATION_NOTES.md` for full OpenAlice assessment
- Alpaca paper base URL: `https://paper-api.alpaca.markets`
- Paper account: $100,021.77 net liq (as of 2026-06-14 assessment)

---

## Next Actions

- [ ] Re-run scanner with 90-day lookback to improve live cointegration alignment
- [ ] Monitor first 10 cycles for z-score build and signal generation
- [ ] Review half-life threshold — consider raising MIN_HALF_LIFE to 3 or lowering to 1.5
- [ ] Run `risk/performance.py` after first week of operation
