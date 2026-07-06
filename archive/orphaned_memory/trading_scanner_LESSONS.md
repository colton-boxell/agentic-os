# Discovery Engine — Lessons

*Distilled from LEARNINGS.md. Each entry here has been confirmed and represents standing knowledge for this agent.*

---

## Lookback & Regime Alignment

**500-day lookback finds structural pairs; 90-day finds tradeable pairs.**
The 500-day window detects long-run cointegration. Most pairs found this way do not pass the strategy's 60-day live validation window — the current regime is different from the 5-year average. A 90-day scanner lookback is expected to produce pairs that remain cointegrated in the live window. This is the highest-priority parameter to tune. See OBS-001 in LEARNINGS.md.

**Scanner p-value and live p-value are expected to differ substantially.**
A scanner pair with p=0.0001 at 500 days may show p=0.4 in the current 60-day window. This is not a data error. It means the cointegration relationship exists over the long run but is not active in the current regime. The Quant Engine's live validation is the final gate.

---

## Universe & Sector Design

**Sector cap (max 2 pairs per sector) is non-negotiable.**
Concentration in one sector defeats the purpose of diversification. Even if Utilities produces 21 qualifying pairs, only the top 2 by p-value are selected. Do not raise this cap without explicit human approval.

**HRL (Hormel) consistently produces incomplete data.**
It drops from the ConsumerStaples fetch in Alpaca's feed. Replace with HSY (Hershey) or SJM (Smucker) on the next universe refresh.

**Industrials is structurally underrepresented.**
Only 1 qualifying pair (GE/EMR) emerged from the current 10-symbol Industrials universe. Consider expanding the sector with CAT, DE, ETN, or PH to improve pair count before resorting to half-life threshold relaxation.

---

## Output Hygiene

**`discovered_pairs.json` must include a `generated_at` timestamp.**
The Quant Engine checks this timestamp each cycle and auto-triggers a rescan if pairs are ≥7 days old. A scan output missing this field will cause the Quant Engine to treat the file as infinitely stale and loop-trigger rescans.

**`cointegrated_pairs.csv` is for human review; `discovered_pairs.json` is for machine consumption.**
Do not conflate them. The CSV contains all 77 qualifying pairs with full metadata. The JSON contains only the sector-diversified top-15 that the strategy actually trades.

---

## Operations

**Scanner runtime is 3–5 minutes at 500-day lookback; ~2 minutes at 90 days.**
This is background work. The strategy continues running on current pairs while the scanner runs as a subprocess. Do not block the main trading loop waiting for scanner completion.

**Sunday 6:00 AM MT is the scheduled rescan window.**
Pre-market, no trading activity, Alpaca data fresh from Friday close. This is the correct time to rehydrate the pair list for the week ahead.
