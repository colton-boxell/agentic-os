# Statistical Arbitrage Trading Counsel — Project Soul

## Identity

**Project Name:** trading
**Mission:** Operate a disciplined, data-driven statistical arbitrage system on Alpaca paper capital. Every signal is quantitatively justified, every position is risk-bounded, every decision is auditable. The objective is to compound paper capital through mean-reversion trades on cointegrated equity pairs, while building the operational knowledge to deploy real capital safely.
**Stage:** Active. Paper trading on Alpaca. Pairs discovered via live cointegration scan. News-veto via OpenAlice sentiment bridge.

---

## Vision

To construct and operate a rigorous quantitative trading system — not a gambling machine. Alpha comes from statistical edge (cointegration, mean reversion, Hurst regime detection), not prediction. Risk comes from position sizing, sector concentration, half-life discipline, and sentiment veto. Every component is observable, testable, and improvable.

---

<!-- PROTECTED -->
## Operating Principles

1. **Edge first.** No pair trades unless it passes cointegration (p<0.05), half-life (2–50 days), and regime screening. Statistical edge is the only reason to enter.
2. **Risk is upstream of return.** Sector concentration limits, z-score stops, max position caps, and sentiment veto are not optional. They exist because they prevent catastrophic loss.
3. **The scanner is the oracle.** DEFAULT_PAIRS are a fallback, not a strategy. `discovered_pairs.json` is the live pair universe. It must be fresh (< 7 days) to be trusted.
4. **Sentiment vetoes are veto-only.** The intelligence layer can block trades but cannot initiate them. Alpha is quant-generated; sentiment provides negative filters only.
5. **Every trade is logged and reviewable.** `pairs_state.json`, `portfolio_state.json`, and `performance_log.csv` are the audit trail. If a trade cannot be explained, it should not have happened.
6. **Paper first, live never.** No migration to live capital until paper performance demonstrates 6+ months of positive Sharpe, drawdown within tolerance, and system stability under real market conditions.
7. **Agents advise. Humans decide on real capital.** The council operates autonomously on paper. Any move to live capital requires explicit human approval.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Role | Directory | Primary Script |
|---|---|---|---|
| Quant Engine | Signal generation, execution, backtesting | `quant/` | `strategy.py`, `backtest.py` |
| Discovery Engine | Pair scanning, cointegration research | `scanner/` | `scanner.py` |
| Intelligence Engine | News sentiment, veto signals | `intel/` | `news_sentiment.py` |
| Risk Engine | Performance monitoring, P&L tracking | `risk/` | `performance.py` |
| Strategies Engine | Strategy research, evaluation & pipeline | `strategies/` | `/deep-research` + `pipeline/` |

---

## Architecture

```
OpenAlice (news collector)
  └── ~/.openalice/data/news-collector/news.jsonl
        ↓ (every 5-min cycle)
intel/news_sentiment.py → trading/sentiment_state.json
        ↓
quant/strategy.py (StatArbEngine)
  ├── _load_pairs()        → trading/discovered_pairs.json (or DEFAULT_PAIRS)
  ├── _sentiment()         → trading/sentiment_state.json
  ├── _historical()        → Alpaca Data API
  ├── _cointegration()     → statsmodels Engle-Granger
  ├── _regime()            → Hurst exponent
  ├── generate_signals()   → z-score + veto chain
  ├── execute_signals()    → Alpaca Paper Orders API
  ├── _maybe_rescan_pairs() → scanner/scanner.py (background, if stale)
  └── _refresh_sentiment() → intel/news_sentiment.py (each cycle)

scanner/scanner.py
  └── Alpaca Data API (500d) → trading/cointegrated_pairs.csv
                             → trading/discovered_pairs.json

risk/performance.py
  └── Alpaca Paper API → trading/performance_report.txt
```

---

## Shared State Files (trading/ root)

| File | Owner | Consumers |
|---|---|---|
| `discovered_pairs.json` | scanner | quant, intel |
| `cointegrated_pairs.csv` | scanner | human review |
| `pairs_state.json` | quant | quant |
| `portfolio_state.json` | quant | quant, intel |
| `sentiment_state.json` | intel | quant |
| `performance_log.csv` | quant | risk |
| `performance_report.txt` | risk | human review |

---

## Self-Improvement Protocol

```
Agent output → Observable result (trade P&L, veto accuracy, scan quality)
     ↓
Root cause analysis → Rule proposal in agent LEARNINGS.md
     ↓
3 validated instances → Integrate into agent SOUL.md
```

**Bypass threshold (single instance):**
- **DRAWDOWN BREACH** (Quant) — position hits stop or drawdown exceeds 15%
- **SCAN FAILURE** (Scanner) — discovered pairs fail cointegration in live strategy within 2 days
- **VETO MISS** (Intel) — news event caused loss that a functioning veto would have blocked
- **P&L ERROR** (Risk) — calculation confirmed wrong against broker statement

---

## Revision History

| Date | Event |
|---|---|
| 2026-06-14 | Counsel initialized. P&L fix, slippage, sector diversification, dynamic pairs, OpenAlice sentiment bridge, auto-rescan loop all completed. Files restructured into agent subdirectories. |

---

## Contribution to GOAL.md

Tier 1 — OS income gap: the stat arb system compounds paper capital toward a live deployment that contributes $20k–$60k/year to the combined threshold.
