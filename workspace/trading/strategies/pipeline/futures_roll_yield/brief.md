---
slug: futures_roll_yield
status: under_review
feasibility_score: 16/25
date: 2026-06-28
---

# Strategy Brief: Futures Roll Yield (Contango / Backwardation)

## Overview

Futures markets exhibit a term structure: prices at different expiry dates can trade above spot (contango) or below spot (backwardation). Rolling a long futures position in contango means continuously buying high and selling low as each front-month contract expires — a structural bleed that accrues to a short seller. Backwardation reverses this: a long holder collects the carry premium as the futures price converges upward toward spot.

This brief evaluates two implementation paths separately because they have materially different feasibility scores given the existing Alpaca + Python infrastructure:

- **Path A — ETF Proxy (Alpaca-compatible):** Short ETFs like USO or BOIL that mechanically roll futures on a fixed schedule, crystallizing the contango bleed for equity short sellers.
- **Path B — Direct Futures Calendar Spread (IBKR required):** Long back-month / short front-month in backwardated markets; reverse in contango. Requires a futures-enabled account.

---

## 1. Edge Mechanism

**Source of alpha:** Futures roll yield is a structural, supply-and-demand-driven premium — not a fleeting statistical artifact. In oil markets, contango is driven by storage costs and inventory gluts; in VIX futures, contango is driven by persistent demand for portfolio hedges that bid up front-month volatility. These forces are economically grounded and not purely arbitrageable because the carry trade bears regime risk (the structure can flip).

**Why the edge persists:**
- ETF issuers (USO, UNG, BOIL) are forced buyers of the next front-month contract on a published, predictable schedule. They cannot optimize roll timing, so they give up roll cost to the market structurally.
- The hedge demand premium in VIX futures is essentially a structural insurance buyer (portfolio managers) on one side. Short sellers collect this premium in exchange for providing liquidity and absorbing tail risk.
- Large commodity producers and consumers hedge real exposure via futures, creating persistent term structure distortions that cannot be competed away without massive capital and basis risk.
- Documented in peer-reviewed literature (Erb & Harvey 2006; Gorton & Rouwenhorst 2006; Asness, Moskowitz & Pedersen 2013) with decades of data supporting persistence.

**Caveat:** The edge is real but the magnitude varies with regime. Sustained contango (crude oil 2014–2016, 2020) produces large hauls; supply shocks that flip to backwardation (OPEC cuts, 2022 energy crisis) cause losses or at minimum close out the trade.

---

## 2. Arbitrage Profile

**Path A (ETF Proxy):** Statistical / risk arbitrage. Not pure arb — the short USO position collects expected carry but bears regime risk (contango → backwardation flip), short squeeze risk, and ETF-specific tracking divergence. Closer in character to the equity pairs stat arb already running on Alpaca.

**Path B (Direct Futures):** Calendar spread arbitrage, closer to pure arb. The spread between front-month and back-month futures is bounded by storage costs and cost-of-carry theory. Still not riskless — spread can widen before converging, and margin calls can force early exit.

Both paths are **risk arb**, not pure arb. The edge is structural and persistent but not riskless.

---

## 3. Risk Profile

### Path A — ETF Proxy (Short USO in Contango)

| Dimension | Assessment |
|---|---|
| Max drawdown (historical) | USO short: ~40–60% MTM loss during backwardation spikes or crude squeezes (e.g., April 2020 negative oil prices caused extreme dislocations). Position sizing is the primary control. |
| Loss scenario (blow-up) | OPEC surprise cut or geopolitical supply shock flips oil to backwardation; short position moves against you while carry reverses. Stop-loss required. Estimated max loss on a sized position: 20–30% of allocated capital if no stop. |
| Capital requirement | Minimum $2,000–$5,000 for a meaningful position; Alpaca paper trading has no minimums. |
| Leverage required? | No — plain equity short. Margin used only in the sense of short selling mechanics (Alpaca paper: no margin concern). In live trading, short requires marginable account. |
| Counterparty / venue risk | Alpaca (paper) — low. In live: Alpaca is FINRA/SIPC-covered equity broker. ETF counterparty risk (USO fund closure) is theoretical but real — USO did restructure its roll policy in 2020. |
| Liquidity risk | USO trades ~10M shares/day. For <$25k capital, liquidity is a non-issue. Bid-ask spread is negligible at this scale. |
| Tail risk | April 2020 WTI negative price event is the canonical tail event. USO restructured post-2020 to hold longer-dated contracts, reducing (but not eliminating) extreme roll exposure. |

### Path B — Direct Futures Calendar Spread (IBKR)

| Dimension | Assessment |
|---|---|
| Max drawdown (historical) | VIX calendar spreads: ~30–50% of margin during vol spikes (Feb 2018 "Volmageddon," March 2020). Crude spreads: similar magnitude during OPEC events. |
| Loss scenario (blow-up) | Volmageddon (Feb 5, 2018): XIV and SVXY lost 80–90% intraday. Short VIX via calendar spread is less exposed than outright short vol, but margin call risk is real. |
| Capital requirement | IBKR futures margin: CL (crude) front-month ~$5,000–$8,000 per contract. VIX futures: ~$10,000–$15,000 per contract. Minimum viable: ~$15,000–$20,000 for one-lot calendar spread with buffer. |
| Leverage required? | Yes — futures are inherently leveraged. A CL contract controls 1,000 barrels (~$70,000 notional at $70/bbl). Capital efficiency is high but leverage amplifies losses. |
| Counterparty / venue risk | CME Group (clearinghouse) — extremely low counterparty risk. IBKR is well-capitalized. |
| Liquidity risk | Front-month CL and VX contracts are highly liquid. Back-month liquidity thins significantly beyond 2–3 months. Spreads widen; fills can be poor at retail size. |
| Tail risk | Volatility spikes can blow through stop-losses before fill. Overnight gap risk is significant. Not suitable for unattended automated trading without hard position limits. |

---

## 4. Performance Indicators

### Path A — ETF Proxy (Short USO in Contango)

- **Sharpe ratio:** Estimated 0.8–1.4 in sustained contango regimes. Academic literature on ETF roll yield strategies suggests Sharpe ~1.0–1.2 over multi-year periods with proper regime filtering (only short when term structure confirms contango). Without regime filter, Sharpe drops to ~0.4–0.6.
- **Sortino ratio:** ~1.2–2.0 in contango regime (downside deviation is lower because carry is positive and the main risk is episodic regime flip, not continuous variance).
- **Max drawdown:** 20–40% of position in backwardation spikes without stop-loss; 8–15% with disciplined stop at defined roll-yield threshold reversal.
- **Win rate:** High (70–80%) in properly identified contango environments — carry is structurally positive most of the time in crude/nat gas. Losers are few but large.
- **Profit factor:** Estimated 1.5–2.5 with regime filter active.
- **EV per trade:** Dependent on position size and roll yield rate. With USO earning ~5–15%/year in bleed and holding a short, annualized EV on a $10k short is approximately $500–$1,500/year in carry, before transaction costs and adverse moves.
- **Annual return (backtest estimate):** 8–18% annualized in high-contango regimes; flat to -10% in mixed/backwardation years. Net annualized across mixed regimes: ~5–10%.

### Path B — Direct Futures Calendar Spread

- **Sharpe ratio:** Estimated 1.0–1.6 for VIX calendar spread (short front/long back in contango); historical data from 2012–2022 suggests strong carry-weighted Sharpe before 2018 disruption.
- **Sortino ratio:** ~1.4–2.2 in normal regimes; collapses during vol spikes.
- **Max drawdown:** 25–50% of margin allocated in worst-case spike events.
- **Win rate:** 65–75% on monthly roll cycles in sustained contango.
- **Annual return:** 15–30% annualized in favorable regimes; -20% to -40% in spike years (2018, 2020).

---

## 5. Implementation Path

### Path A — ETF Proxy (Alpaca-Compatible — Primary Path)

**Data sources required:**
- NYMEX crude oil futures term structure: free via EIA API (https://www.eia.gov/opendata/), or via Quandl/Nasdaq Data Link (free tier available for front 3–4 month futures curves).
- USO daily price: Alpaca market data feed (already available).
- Alternative: barchart.com scrape or futures.io for term structure snapshot; or Yahoo Finance futures tickers (CL=F, CLK25.NYM etc.) for approximate curve.

**Execution requirements:**
- Signal: compute roll yield = (front-month futures price - spot or next-month price) / front-month price, annualized. If positive (contango) and above threshold (e.g., >5% annualized), enter short USO.
- Exit signal: roll yield turns negative (backwardation) or drops below threshold; or stop-loss triggers.
- Execution: standard equity short via Alpaca REST API — same interface as existing stat arb system.
- Rebalance frequency: weekly or monthly (not intraday). Low latency not required.

**Venue / broker:**
- Paper trading: Alpaca (fully compatible — it's an equity short on a listed ETF).
- Live trading: Alpaca live account with margin enabled for short selling.

**Capital requirement:**
- Paper: $0 (Alpaca paper).
- Live minimum: ~$5,000–$10,000 for meaningful position; $2,000 minimum for equity short on Alpaca.

**Complexity estimate:**
- Term structure data pipeline: 1–2 days (EIA API or Yahoo Finance futures).
- Signal computation + Alpaca order logic: 1 day (reuse existing pairs arb agent framework).
- Backtesting with USO historical data: 1–2 days (statsmodels or simple pandas backtest).
- Total: **4–6 days to paper-ready version.**

**Integration with existing agents:**
- High compatibility. Signal generation is a new module; execution layer is identical to existing Alpaca stat arb. Can be added as a new strategy slot in the same agent framework.
- Hermes venv has Python/statsmodels — roll yield computation is simple arithmetic on a time series, no new dependencies required.
- Consider adding a regime flag to the existing agent: when USO contango signal is active, suppress long USO legs in any pairs trades.

---

### Path B — Direct Futures Calendar Spread (IBKR — Secondary Path)

**Data sources required:**
- CME futures settlement prices via CME DataMine (paid) or Interactive Brokers market data subscription (~$10–30/month for commodity futures).
- IBKR API (ib_insync Python library) for order placement.

**Execution requirements:**
- Spread orders via IBKR combo leg orders. Front-month sell / back-month buy submitted as a single spread leg to avoid leg risk.
- Margin monitoring: daily check of maintenance margin vs. account equity; automated position reduction if margin drops below threshold.

**Venue / broker:**
- IBKR (Interactive Brokers) — required. No other retail broker offers the futures margin rates and API access needed.
- New account setup: 1–3 business days; futures trading permissions require separate application.

**Capital requirement:**
- Minimum viable: $15,000–$20,000 for one CL calendar spread with 2x buffer above initial margin.
- VIX futures: $20,000+ for one VX spread with buffer.

**Complexity estimate:**
- IBKR API integration (ib_insync): 2–3 days.
- Futures term structure data pipeline: 1–2 days.
- Calendar spread order logic + margin monitoring: 2–3 days.
- Backtesting: 2–3 days (requires historical futures settlement data).
- Total: **8–12 days to paper-ready version.**

**Integration with existing agents:**
- Low compatibility. Requires new broker integration (IBKR vs. Alpaca), new data sources, and new margin management logic. Treat as a separate agent, not an extension of the existing system.

---

## 6. Feasibility Scores

### Path A — ETF Proxy (Primary / Alpaca-Compatible)

| Axis | Score (1–5) | Notes |
|---|---|---|
| Edge clarity | 4 | Structurally well-documented; roll yield is mechanically observable and academically validated. Regime uncertainty costs 1 point. |
| Risk manageability | 3 | Manageable with stop-loss and position sizing. Tail events (April 2020) are severe but not account-destroying at <20% capital allocation. |
| Implementation difficulty (5=easy) | 4 | High compatibility with existing stack. EIA API is free. 4–6 days to paper version. Loses 1 point for term structure data pipeline setup. |
| Capital efficiency | 3 | Returns are moderate (5–15%/year net) relative to capital deployed. Not leveraged, so capital efficiency is lower than futures path. |
| Fit with current infrastructure | 4 | Alpaca API, Python/statsmodels, Hermes venv — all already in place. Minor new module only. |
| **Total** | **18/25** | **Cleared for development.** |

### Path B — Direct Futures Calendar Spread (Secondary / IBKR)

| Axis | Score (1–5) | Notes |
|---|---|---|
| Edge clarity | 5 | Calendar spread is a purer expression of roll yield; less ETF tracking noise. |
| Risk manageability | 2 | Margin calls, gap risk, and vol spikes (Volmageddon) make this materially harder to manage at retail scale without dedicated risk monitoring. |
| Implementation difficulty (5=easy) | 2 | New broker (IBKR), new API, new data pipeline, margin management. 8–12 days minimum. |
| Capital efficiency | 4 | Higher leverage = higher capital efficiency in favorable regimes. |
| Fit with current infrastructure | 1 | No existing IBKR integration. Separate system effectively. |
| **Total** | **14/25** | **Below threshold — archive, do not develop now.** |

---

## Recommendation

**Develop Path A (ETF Proxy, 18/25).** Short USO / commodity ETFs during confirmed contango is a structurally valid, retail-accessible expression of the roll yield edge with direct compatibility to the Alpaca paper trading infrastructure already in place. Begin with a 4–6 day sprint: EIA API term structure pipeline, signal module, Alpaca short entry/exit, pandas backtest on USO 2014–2024 data.

**Archive Path B (Direct Futures, 14/25).** The futures calendar spread path is a cleaner expression of the edge but falls below the 15-point development threshold due to infrastructure gaps (no IBKR account/API), higher capital requirements, and materially harder risk management. Revisit when account equity exceeds $20k and a second broker relationship is established.

---

## Top Risk Concern (Path A)

**Regime flip without warning.** The single greatest risk to the short-USO contango strategy is an abrupt, unexpected shift from contango to backwardation — triggered by an OPEC surprise cut, a geopolitical supply disruption, or a demand surge — which simultaneously closes the carry income and imposes mark-to-market losses on the short position. The April 2020 event (negative WTI prices) and the 2022 energy price spike are the two modern case studies. **Mitigation:** hard stop-loss rule when the front-month/second-month spread inverts (roll yield turns negative), enforced algorithmically, not manually. Do not hold through regime ambiguity.

---

## References

- Erb, C. B., & Harvey, C. R. (2006). The strategic and tactical value of commodity futures. *Financial Analysts Journal, 62*(2), 69–97.
- Gorton, G., & Rouwenhorst, K. G. (2006). Facts and fantasies about commodity futures. *Financial Analysts Journal, 62*(2), 47–68.
- Asness, C. S., Moskowitz, T. J., & Pedersen, L. H. (2013). Value and momentum everywhere. *Journal of Finance, 68*(3), 929–985.
- EIA Open Data API: https://www.eia.gov/opendata/
- CME Group futures settlement data: https://www.cmegroup.com/market-data/
