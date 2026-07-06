# Intelligence Engine — Lessons

*Distilled from LEARNINGS.md. Each entry here has been confirmed and represents standing knowledge for this agent.*

---

## Veto Logic

**Sentiment vetoes trades; it never initiates them.**
The only output of this engine is a block signal in `sentiment_state.json`. It has no authority to suggest entries, rank pairs, or modify strategy parameters. If this boundary is unclear, re-read the SOUL.

**Zero articles = neutral (0.0), not bearish.**
Absence of news does not constitute a negative signal. A ticker with no coverage in the 4-hour window gets a score of 0.0 and is not vetoed. Do not invert this logic.

**The ±0.3 veto threshold is deliberately high.**
Financial keyword matching is a blunt instrument. False signals are expected. The threshold exists to suppress false vetoes, not to maximize sensitivity. Lowering it below ±0.2 will produce more false positives than true positives.

---

## Coverage

**All tickers in `discovered_pairs.json` must have company name aliases.**
Bare ticker matching (e.g., `\bDUK\b`) misses headlines that use company names ("Duke Energy cuts dividend…"). As of 2026-06-14, aliases have been added for all 21 active-pair tickers. Update aliases every time the scanner writes a new pair list.

**Ticker `C` (Citigroup) relies entirely on its aliases.**
The bare `\bC\b` regex false-positives on any sentence starting with the letter C. Never use bare-symbol matching for single-character tickers.

---

## Infrastructure

**OpenAlice is a dependency, not critical path.**
If `~/.openalice/data/news-collector/news.jsonl` is unavailable, the sentiment engine defaults all scores to 0.0 and trading continues unvetoed. This is the correct behavior — the veto layer is advisory. Do not halt trading because the news feed is down.

**CoinDesk, ECB Press, and SCMP Business are low-signal feeds for US equity pairs.**
They were enabled at system initialization but produce near-zero ticker matches. Candidates for disabling to reduce processing noise on the next feed configuration pass.

**Early-morning feed windows are macro-heavy.**
Equity-specific feeds (Yahoo Finance, Seeking Alpha) produce minimal ticker matches before 8:00 AM MT. Scores of 0.0 across all tickers in the first cycle of the day are expected behavior, not a coverage failure.
