# Discovery Engine — Current Memory

*As of: 2026-06-27 | Stage: Last scan 2026-06-14 (500-day), rescan overdue — next scheduled Sunday*

---

## Last Scan

| Field | Value |
|---|---|
| Date | 2026-06-14T13:38:46Z |
| Lookback | 500 days |
| Symbols fetched | 29/30 (HRL dropped — incomplete data) |
| Total pairs tested | ~100 intra-sector combinations |
| Cointegrated pairs found | 77 (p<0.05, 1<hl<45) |
| Written to discovered_pairs.json | 15 (max 2/sector) |

---

## Scan Results by Sector

| Sector | Pairs Found |
|---|---|
| Utilities | 21 |
| Healthcare | 18 |
| REITs | 12 |
| Financials | 10 |
| Tech | 9 |
| Energy | 4 |
| ConsumerStaples | 2 |
| Industrials | 1 |

---

## Top 5 Pairs (by p-value)

| Pair | Sector | p-value | Half-Life |
|---|---|---|---|
| MRK/AMGN | Healthcare | 0.000144 | 7.2d |
| GIS/MKC | ConsumerStaples | 0.000166 | 9.1d |
| DUK/PPL | Utilities | 0.000204 | 6.0d |
| WFC/AXP | Financials | 0.000521 | 6.9d |
| SRE/XEL | Utilities | 0.000562 | 8.5d |

---

## Known Issues

1. **500-day lookback produces pairs that fail live 60-day validation** — Most top scanner pairs show p>0.4 when the Quant Engine re-validates on the current 60-day window. Structural cointegration ≠ current-regime cointegration.
2. **HRL (Hormel) consistently drops** — Incomplete data in Alpaca feed for ConsumerStaples. Consider replacing with HSY or SJM.
3. **Industrials underrepresented** — Only 1 qualifying pair (GE/EMR) found. Consider expanding universe or reducing half-life threshold for Industrials.

---

## Next Actions

- [ ] Re-run with 90-day lookback and compare live cointegration alignment
- [ ] Replace HRL with HSY or SJM in ConsumerStaples universe
- [ ] Consider sector-specific half-life thresholds (Utilities tend toward shorter half-lives)
- [ ] Next auto-rescan triggers 2026-06-21 (7-day freshness window)
