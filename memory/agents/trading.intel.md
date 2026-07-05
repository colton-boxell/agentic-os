# Intelligence Engine — Current Memory

*As of: 2026-06-27 | Stage: OpenAlice active, equity feeds enabled, no trade vetoes yet*

---

## OpenAlice Status

| Item | Value |
|---|---|
| Running | Yes (background, port 47331/47333) |
| News JSONL | `~/.openalice/data/news-collector/news.jsonl` |
| Articles in buffer | 151 items recovered on startup |
| Dedup keys tracked | 220 |
| Active feeds | 13/28 |
| Collection interval | Every 10 minutes |

---

## Enabled Feeds (13)

| Feed | Relevance |
|---|---|
| Yahoo Finance | ✅ High — equity movers, earnings |
| Seeking Alpha | ✅ High — equity analysis |
| WSJ Business | ✅ High — corporate news |
| CNBC Markets | ✅ High — US equity market |
| CNBC Finance | ✅ High — general finance |
| WSJ Markets | ✅ Medium — market coverage |
| MarketWatch Top Stories | ✅ Medium — broad market |
| CNBC Economy | ⚠️ Low — macro, rarely names equities |
| Federal Reserve Press | ⚠️ Low — macro only |
| ECB Press | ⚠️ Low — macro only |
| Nikkei Asia | ⚠️ Low — APAC, rarely names US equities |
| SCMP Business | ⚠️ Low — China-focused |
| CoinDesk | ❌ Irrelevant — crypto only |

**Candidates for disabling:** CoinDesk, ECB Press, SCMP Business (low signal-to-noise for US equity pairs)
**Candidates for enabling:** MarketWatch Real-time (noisy but fast for intraday), CNBC Top News

---

## Current Sentiment State

Last run: 2026-06-14 (early morning session)
- 67 articles in 4-hour window
- 0 ticker matches (early morning feeds are macro/crypto heavy)
- All scores: 0.0 (neutral)

**Known issue:** Equity-specific feeds (Yahoo Finance, Seeking Alpha) were only enabled today. First meaningful ticker matches expected in next 1–2 collection cycles.

---

## Ticker Coverage (28 tickers from discovered_pairs.json)

| Ticker | Alias Coverage |
|---|---|
| MRK | "merck" |
| AMGN | not in alias map — bare ticker only |
| GIS | not in alias map — bare ticker only |
| MKC | not in alias map — bare ticker only |
| DUK | not in alias map — bare ticker only |
| PPL | not in alias map — bare ticker only |

**Gap:** Resolved 2026-06-14 — company name aliases have been added for all active-pair tickers (AMGN, GIS, MKC, DUK, PPL, WFC, AXP, SRE, XEL, INTC, CSCO, PLD, VTR, C, V, PSX, VLO, AMT, CAG, GE, EMR). Headlines using company names now match. NOTE: ticker 'C' (Citigroup) relies on its aliases — the bare \bC\b regex would false-positive on any sentence starting with "C".

---

## Next Actions

- [ ] Add company name aliases for all 15 active pairs: AMGN (Amgen), GIS (General Mills), MKC (McCormick), DUK (Duke Energy), PPL (PPL Corp), SRE (Sempra), XEL (Xcel Energy), INTC (Intel), PLD (Prologis), VTR (Ventas), PSX (Phillips 66), VLO (Valero), CAG (ConAgra), GE (General Electric), EMR (Emerson)
- [ ] Disable CoinDesk, ECB Press, SCMP Business to reduce noise
- [ ] Monitor first week of equity feed coverage for ticker match rates
- [ ] Consider lowering LOOKBACK_HOURS from 4 to 2 for more recent signal sensitivity
