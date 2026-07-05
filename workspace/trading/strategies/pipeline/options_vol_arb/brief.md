---
slug: options_vol_arb
status: under_review
feasibility_score: 12/25
date: 2026-06-28
---

# Strategy Brief: Implied Volatility vs. Realized Volatility Arbitrage (Delta-Neutral)

## Overview

This strategy exploits the empirically documented variance risk premium (VRP): implied volatility (IV) embedded in equity options prices systematically exceeds subsequent realized volatility (RV). The excess IV is compensation sellers demand for bearing negative skewness and tail risk. A delta-neutral short options position — short straddle or strangle hedged at regular intervals — harvests this premium as time decay (theta) exceeds the realized P&L drag from delta-hedging costs.

**Key academic foundations:** Bakshi & Kapadia (2003), Carr & Wu (2009), Bollerslev et al. (2009). The VRP is one of the most replicated empirical regularities in options markets.

**Variants evaluated:**
1. Short straddle/strangle on SPX/SPY, delta-hedged daily
2. VIX futures roll (short front-month, contango harvest)
3. Dispersion trading (short index vol, long single-name vol)
4. Calendar spread (front vs. back month term structure)

---

## 1. Edge Mechanism

**Source of alpha:** The variance risk premium — the persistent gap between IV (implied by option prices via Black-Scholes or similar) and subsequently realized RV measured over the option's life. On SPX, this gap has historically averaged 2–5 volatility points (e.g., IV of 18 vs. RV of 13–15). Sellers of options collect premium sized at IV; their actual hedging cost is sized at RV. The spread is the structural edge.

**Why it persists:** Three reinforcing structural factors keep the VRP alive:

1. **Demand-side skew:** Institutions and retail investors continuously buy puts for portfolio insurance regardless of price. This creates persistent buying pressure that inflates put IV above fair value.
2. **Behavioral risk aversion:** Market participants overprice tail scenarios — fear is monetizable. Sellers of tail risk are compensated for absorbing psychological discomfort.
3. **Capacity constraints:** The strategy has meaningful blow-up risk (see Risk Profile), which limits the capital willing to sit on the short side. A finite supply of risk-tolerant vol sellers keeps the premium from arbitraging away.

**Caveat:** The edge is real but lumpy. It is extracted via hundreds of small winning trades punctuated by occasional severe drawdowns. It is not arbitrage in any pure sense — it is compensation for bearing negative skew and left-tail exposure.

---

## 2. Arbitrage Profile

**Classification: Statistical / Risk Arbitrage**

This is not pure arbitrage. There is no locked-in riskless profit. The VRP is a long-run positive-expectation bet that:
- IV will, on average and over time, exceed the RV that materializes
- Delta-hedging will sufficiently offset directional exposure
- The trader survives drawdowns to collect the long-run premium

Dispersion trading has a stronger "structural arb" flavor — index IV is mechanically bounded by its constituent IVs via correlation math — but still carries substantial regime risk.

VIX futures roll is closest to a carry trade: you earn a structural carry when the curve is in contango, but you are short volatility into an event-driven spike.

---

## 3. Risk Profile

| Dimension | Assessment |
|---|---|
| **Max drawdown (historical)** | Severe. Short SPX straddles lost 30–50%+ of account in Feb 2018 (VIX doubled in 2 days), March 2020 (VIX hit 85), Aug 2015. These are not tail scenarios — they occur every 2–4 years. |
| **Loss scenario (blow-up)** | XIV/SVXY February 2018 collapse wiped 90%+ in a single session for leveraged short-vol products. For unleveraged short straddles: a 10-sigma move can produce losses many multiples of premium collected. The blow-up risk is real and historically frequent enough to call it a regime risk, not a tail risk. |
| **Capital requirement** | Minimum viable: ~$5k–$10k for single-leg SPY options with tight position sizing. SPX options require $25k+ margin. Realistic account for diversified implementation: $25k. |
| **Leverage required?** | Not strictly required, but most implementations use it. Unleveraged short straddles still carry mark-to-market drawdown far exceeding premium collected. Margin requirements expand in high-vol regimes, exactly when losses are mounting. |
| **Counterparty / venue risk** | Low for exchange-traded options (CBOE, NASDAQ). Broker-specific risk: if broker halts trading or raises margin requirements mid-event (as many did in March 2020), forced liquidation at worst-possible prices is a real scenario. |
| **Liquidity risk** | Moderate to high in stress. SPY/SPX options are highly liquid in normal conditions. In a vol spike, bid-ask spreads on puts can widen 10–20x. Exiting a losing short options position in a crisis means selling into a market that doesn't want to buy. |
| **Tail risk** | This IS the tail risk strategy — you are explicitly selling it. Negative skew, excess kurtosis. The Kelly criterion for this strategy is low; most practitioners recommend sizing at 10–25% of Kelly to survive drawdowns. |

**Summary:** This strategy has an asymmetric payoff structure that is the inverse of what retail traders normally expect — many small wins, rare catastrophic losses. Position sizing and regime filters are not optional; they are load-bearing.

---

## 4. Performance Indicators

All figures are estimates derived from published research and strategy backtests. Actual results vary significantly by implementation, hedge ratio, and position sizing.

| Metric | Estimate / Range | Notes |
|---|---|---|
| **Sharpe ratio** | 0.5–1.5 (calm regimes); 0.0–0.5 (full-period including crises) | Published backtests on SPX short straddles (1996–2020) cluster around 0.6–0.8 full-period. Higher in low-vol environments. |
| **Sortino ratio** | 0.8–1.8 | Better than Sharpe because upside deviation is bounded (max profit = premium collected). Misleadingly flattering. |
| **Max drawdown** | 30–60% (account-level, conservative sizing) | With aggressive sizing or leverage, drawdown can exceed 100% (ruin). |
| **Win rate** | 65–80% of expiration cycles profitable | High win rate is the allure; disguises severity of losing trades. |
| **Profit factor** | 1.3–2.0 in calm regimes | Compressed dramatically by occasional losing months. |
| **EV per trade** | ~$50–$200 per SPY strangle (estimated, 1-lot, 30–45 DTE) | Highly sensitive to IV entry level, hedge cost, and bid-ask friction. |
| **Annual return (paper/backtest)** | 8–20% (unleveraged, conservative sizing) | Wide range depending on regime, delta-hedge frequency, and entry rules. |

**Target Sharpe >1.0 assessment:** Achievable in specific regimes (elevated IV environment with mean-reversion, calm subsequent RV), but unlikely to be sustained full-cycle without a robust regime filter that avoids initiating positions before vol spikes. A naive always-in implementation will struggle to clear 1.0 Sharpe over a 3–5 year horizon that includes a single major vol event.

---

## 5. Implementation Path

### Data Sources Required
- **Options chain data (real-time or EOD):** IV surface, Greeks (delta, gamma, theta, vega), bid/ask. Sources: CBOE DataShop (historical), Polygon.io options feed (~$30–$80/mo), Tastytrade API, IBKR Market Data.
- **Realized volatility calculation:** OHLCV data for underlying (SPY/SPX) — already available via Alpaca equity feed for SPY.
- **VIX and VIX futures data:** CBOE VIX term structure (free via CBOE); futures data via Quandl/CBOE or broker feed.
- **IV rank / IV percentile:** Derived from options chain history — need 252-day IV rolling window to compute IVR.

### Execution Requirements
- Options-enabled brokerage account (paper and live)
- Ability to leg into multi-leg spreads or execute straddles as a unit
- Margin account (Reg-T or Portfolio Margin for capital efficiency)
- Daily delta-hedge execution (market-on-open or limit orders)
- Greeks monitoring: real-time or intraday delta tracking

### Venue / Broker Assessment

| Broker | Options Support | Paper Trading | Notes |
|---|---|---|---|
| **Alpaca** | **NOT AVAILABLE** | N/A | Alpaca does not offer options trading as of mid-2026. This is a hard blocker for current infrastructure integration. |
| **Tastytrade** | Full options, excellent UI | Yes (paperMoney) | Purpose-built for options trading; best retail options platform. Has API (tastytrade-api Python client exists). SPX, SPY, VIX options. Low commissions ($1/contract, capped at $10/leg). |
| **IBKR (Interactive Brokers)** | Full options, multi-leg | Yes | Programmatic API (ib_insync / ibapi). Best for automation. Cheaper commissions at scale. Higher account complexity. |
| **TD Ameritrade / thinkorswim** | Full options | Yes | TOS has strong paper trading but API access is limited (being sunset post-Schwab merger). |

**Recommendation:** Tastytrade for paper trading + live (best retail options experience + Python API). IBKR for programmatic automation if volume warrants it.

### Capital Requirement (Minimum Viable)
- **Paper trading:** Any amount — use Tastytrade paperMoney
- **Live, minimum viable:** $10,000 (SPY options, 1-lot, unleveraged)
- **Live, diversified implementation:** $25,000+ (multiple underlyings, proper position sizing)
- **SPX options:** $50,000+ minimum due to notional size and margin requirements

### Complexity Estimate (Days to Paper Version)

| Component | Effort |
|---|---|
| Tastytrade account setup + paper trading | 1 day |
| Python client for Tastytrade API | 2–3 days |
| IV/RV spread calculation engine | 3–5 days |
| Entry signal logic (IVR threshold, DTE filter) | 2–3 days |
| Delta-hedge automation (daily rebalance) | 3–5 days |
| P&L tracking and Greeks dashboard | 2–3 days |
| Regime filter (VIX level, trend filter) | 2–4 days |
| **Total estimate** | **15–24 days to functional paper system** |

### Integration with Existing Agents

- **Hermes venv:** Can host the new options strategy module. statsmodels already available for RV calculation (rolling window variance).
- **Alpaca integration:** Partially reusable — Alpaca equity feed can supply underlying price data for delta-hedge calculations and RV computation. Options execution layer must be rebuilt on a new broker (Tastytrade/IBKR).
- **Existing cointegration stat-arb:** Complementary in terms of scheduling (options P&L is relatively slow-moving vs. intraday pair signals). The two strategies can coexist in the same agent framework without interference.
- **Agentic OS:** Strategy can be registered as a new agent entry; Vera can schedule daily delta-hedge triggers and weekly expiration management.

---

## 6. Feasibility Score

| Axis | Score (1–5) | Rationale |
|---|---|---|
| **Edge clarity** | 4 | VRP is among the most documented options anomalies. Edge mechanism is well-understood. Uncertainty is in regime persistence, not edge existence. |
| **Risk manageability** | 2 | Left-tail risk is severe and historically recurring. Proper position sizing and regime filters mitigate but cannot eliminate blow-up risk. Retail accounts are particularly vulnerable due to limited diversification. |
| **Implementation difficulty (5=easy)** | 2 | Delta-hedge automation is non-trivial. Options data pipelines are more complex than equity data. New broker API integration required. Greeks tracking, margin monitoring, and expiration management add significant engineering burden. |
| **Capital efficiency** | 2 | Margin requirements expand precisely when you most want to hold or add positions. Unleveraged implementation returns are modest (8–20% annually). Leverage improves returns but compounds blow-up risk. Minimum viable capital is at the high end for this account size profile. |
| **Fit with current infrastructure** | 2 | Alpaca is a hard blocker — zero options infrastructure exists. Entire execution layer must be rebuilt on Tastytrade or IBKR. Equity data feed and Hermes venv are reusable, but the core broker integration is a greenfield build. |
| **Total** | **12/25** | Below the 15-point development threshold. |

---

## Archived Variants (Not Developed at This Time)

**VIX Futures Roll:** Requires futures account, additional margin, and separate data feed. Complexity exceeds current infrastructure. Score: ~10/25.

**Dispersion Trading:** Requires simultaneous short index vol + long single-name vol across 10–30 names. Capital requirement ($50k+) and execution complexity are prohibitive at this account size. Score: ~8/25.

**Calendar Spread:** Lower capital requirement and defined risk, but edge is thin and heavily dependent on IV term structure timing. Worth revisiting as a lower-risk entry point. Estimated score: ~14/25 (borderline).

---

## Recommendation Summary

The VRP edge is real and academically well-supported, but this strategy is **not developable against current infrastructure** without a broker migration. Alpaca's absence of options trading eliminates the execution layer entirely. Beyond the infrastructure gap, the risk profile — specifically the severity and historical frequency of drawdown events — demands a regime filter and position sizing discipline that adds significant implementation complexity above the 15-day estimate for a naive paper version.

**If pursuing:** Begin with Tastytrade paperMoney, a simple SPY short strangle (30–45 DTE, 16-delta), no leverage, with an IVR > 30 entry filter and a hard 2x premium stop-loss. Validate Sharpe on paper over 90+ days before any live capital commitment.

---

*Evaluated by Strategies Engine — 2026-06-28. All performance figures are estimates from published research. Not financial advice.*
