# Strategies Engine — Lessons

*Distilled standing knowledge for strategy research and evaluation. Updated as pipeline strategies move through evaluation and live testing.*

---

## Research Process

**Scope research sessions by domain, not by open-ended "find strategies."**
A query like "crypto funding rate arbitrage on perpetual swaps" produces actionable, sourceable output. A query like "find me profitable strategies" produces noise. The deep-research skill is most effective when the question is specific enough to be falsifiable.

**Every claim in a strategy brief requires a source.**
Academic paper, exchange documentation, practitioner backtest, or verifiable live track record. Undocumented strategy claims ("reportedly achieves 30% annual") should be flagged as unverified and treated as hypotheses to be tested, not premises to build on.

**Feasibility score <15/25 means archive, not abandon.**
A low-scoring strategy today may become viable when capital, infrastructure, or venue access changes. Archive with a note on what would need to change for it to re-enter the pipeline. Don't delete.

---

## Edge Evaluation

**Understand why the edge exists before asking how to capture it.**
A strategy brief that starts with "how do I implement X" without explaining "why X makes money and why it hasn't been arbitraged away" is incomplete. The sustainability of the edge is as important as its current size.

**Distinguish pure arbitrage from statistical arbitrage from risk arbitrage.**
These have different risk profiles and should never be conflated in a brief:
- Pure arb: locked profit, execution risk only
- Statistical arb: probabilistic convergence, spread-widening risk
- Risk arb: outcome-dependent, binary tail risk

**Latency arbitrage is not feasible for retail infrastructure.**
Any strategy that requires sub-100ms execution or co-location to work should be scored 1/5 on "implementation difficulty" and flagged as infeasible unless a slow venue (prediction markets, OTC) is the target.

---

## Risk Profiling

**Define the blow-up scenario before building the upside case.**
For every strategy, the first risk question is: "What does losing everything look like?" Strategies where the answer is "spread blows out and stays there indefinitely" (uncapped loss) require hard stops. Strategies where the answer is "worst case is losing the premium paid" are structurally safer.

**Leverage is a multiplier on both return and ruin.**
Any strategy brief that requires leverage to be capital-efficient must include a leveraged drawdown scenario. A 15% unleveraged drawdown becomes a 75% drawdown at 5× leverage. Model the levered case explicitly.

**Counterparty and venue risk is not optional in the risk profile.**
Crypto DEX arb, prediction market arb, and OTC strategies carry venue and counterparty risk that equity stat arb does not. A Kalshi position is only as good as Kalshi's solvency. This belongs in every brief that touches non-regulated venues.

---

## Known Strategy Patterns (Reference)

**Crypto funding rate arb:** Perpetual swap funding rates on Binance/Bybit/Kraken can deviate significantly from spot. When the funding rate is positive, short perp + long spot locks in the funding payment as carry. Edge erodes when too much capital chases the trade. Check current open interest and funding rate magnitude before sizing.

**Prediction market cross-venue arb:** Polymarket and Kalshi often price equivalent events differently. The discrepancy module (`prediction_market/discrepancy.py`) already detects these. Key risk: markets may not be truly equivalent (different resolution criteria, timing, or scope). Read the resolution rules for both venues before treating a spread as risk-free.

**Forex triangular arb:** Simultaneous conversion across three currency pairs to exploit a pricing inconsistency (e.g., USD→EUR→GBP→USD). True triangular arb requires near-simultaneous execution and tight spreads. Retail FX spreads typically absorb the arbitrage. Most viable on ECN venues with raw spreads + commission pricing.

**Options volatility arb:** Implied volatility (IV) reverts to realized volatility (RV) over time. Long when IV is depressed relative to realized; short (via covered positions) when IV is elevated. Delta-neutral positioning required to isolate the vol exposure from directional risk. Alpaca supports options trading — natural integration point.

**Futures roll yield:** Commodity futures in contango (futures > spot) produce a negative roll yield for long holders. Strategies that short contango rolls or go long backwardated markets capture structural carry. ETF-based implementation (e.g., shorting VXX) is the most retail-accessible path.

---

## Prediction Market Module (Existing)

**The cross-venue spread must account for different resolution criteria.**
Polymarket and Kalshi can price the same political or sports event differently for legitimate reasons: different resolution sources, different timing cutoffs, or slightly different event definitions. A spread is only tradeable if the events are truly equivalent. Verify resolution rules before entering.

**Fractional Kelly at 0.25× is the correct sizing default.**
Full Kelly maximizes geometric growth but produces 50%+ drawdowns in adverse runs. 0.25 Kelly is the established conservative default for strategies with edge uncertainty. Do not raise Kelly fraction without at least 50 closed trades of data.

**Daily loss limit ($1,000) should hard-stop the module, not just log.**
The `risk.py` module tracks the limit but the execution module must check it before each fill. Confirm this check is wired in `execution.py` before running with real capital.
