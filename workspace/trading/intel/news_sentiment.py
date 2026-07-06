"""
news_sentiment.py — OpenAlice news JSONL → sentiment_state.json bridge

Reads ~/.openalice/data/news-collector/news.jsonl, scores recent headlines
per ticker using a financial keyword lexicon, and writes sentiment_state.json
in the exact format strategy.py's _sentiment() method expects.

Run as a cron every 10 minutes (matching OpenAlice's collection interval):
  */10 * * * * cd /opt/data/agentic-os-root/workspace/trading && python news_sentiment.py

Or call once before a manual strategy cycle:
  python news_sentiment.py && python strategy.py --once
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ── Configuration ──────────────────────────────────────────────────────────────

_HERE        = os.path.dirname(os.path.abspath(__file__))
TRADING_ROOT = os.path.dirname(_HERE)

OPENALICE_HOME   = os.environ.get('OPENALICE_HOME', str(Path.home() / '.openalice'))
NEWS_JSONL       = os.path.join(OPENALICE_HOME, 'data', 'news-collector', 'news.jsonl')
SENTIMENT_FILE   = os.path.join(TRADING_ROOT, 'sentiment_state.json')
LOOKBACK_HOURS   = 4   # Only articles published within this window count

# ── Ticker watchlist + company name aliases ────────────────────────────────────
# Keep in sync with DEFAULT_PAIRS in strategy.py.  Aliases let us catch
# "JPMorgan" or "Goldman" in headlines even when the ticker isn't printed.

TICKER_ALIASES: dict[str, list[str]] = {
    # Financials
    'JPM':  ['jpmorgan', 'jp morgan', 'jamie dimon'],
    'BAC':  ['bank of america', 'bofa'],
    'GS':   ['goldman sachs', 'goldman'],
    'MS':   ['morgan stanley'],
    'WFC':  ['wells fargo'],
    'AXP':  ['american express', 'amex'],
    # NOTE: 'C' is a single-letter ticker. The bare-ticker regex \bC\b will
    # false-positive on any sentence starting with "C" (e.g. "Company…").
    # The aliases below are the reliable match path for Citigroup.
    'C':    ['citigroup', 'citi', 'citibank'],
    'V':    ['visa'],
    # Tech
    'MSFT': ['microsoft'],
    'ORCL': ['oracle'],
    'NVDA': ['nvidia'],
    'AMD':  ['advanced micro devices'],
    'INTC': ['intel'],
    'CSCO': ['cisco'],
    # Energy
    'XOM':  ['exxon', 'exxonmobil'],
    'CVX':  ['chevron'],
    'COP':  ['conocophillips', 'conoco'],
    'OXY':  ['occidental', 'occidental petroleum'],
    'PSX':  ['phillips 66'],
    'VLO':  ['valero', 'valero energy'],
    # Utilities
    'DUK':  ['duke energy'],
    'PPL':  ['ppl corp', 'ppl corporation'],
    'SRE':  ['sempra', 'sempra energy'],
    'XEL':  ['xcel energy', 'xcel'],
    # Healthcare
    'JNJ':  ['johnson & johnson', 'johnson and johnson', 'j&j'],
    'ABT':  ['abbott', 'abbott labs', 'abbott laboratories'],
    'PFE':  ['pfizer'],
    'MRK':  ['merck'],
    'AMGN': ['amgen'],
    # Consumer Staples
    'PG':   ['procter & gamble', 'procter and gamble', 'p&g'],
    'CL':   ['colgate', 'colgate-palmolive'],
    'GIS':  ['general mills'],
    'MKC':  ['mccormick'],
    'CAG':  ['conagra', 'conagra brands'],
    # Industrials
    'HON':  ['honeywell'],
    'MMM':  ['3m', '3m company'],
    'GE':   ['general electric'],
    'EMR':  ['emerson', 'emerson electric'],
    # Real Estate
    'PLD':  ['prologis'],
    'VTR':  ['ventas'],
    'AMT':  ['american tower'],
}

# Merge auto-generated aliases written by scanner.py after each discovery run.
# Entries in ticker_aliases.json extend the hardcoded map above without overwriting it.
_AUTO_ALIASES_FILE = os.path.join(TRADING_ROOT, 'ticker_aliases.json')
if os.path.exists(_AUTO_ALIASES_FILE):
    try:
        with open(_AUTO_ALIASES_FILE) as _f:
            for _sym, _aliases in json.load(_f).items():
                if _sym not in TICKER_ALIASES:
                    TICKER_ALIASES[_sym] = _aliases
                else:
                    # Extend existing alias list with any new entries
                    _existing = set(TICKER_ALIASES[_sym])
                    TICKER_ALIASES[_sym] = TICKER_ALIASES[_sym] + [
                        a for a in _aliases if a not in _existing
                    ]
    except Exception:
        pass

WATCHLIST = set(TICKER_ALIASES.keys())

# ── Sentiment lexicon ──────────────────────────────────────────────────────────
# Tuned for equity news: each hit shifts the score ±1 before normalisation.

BEARISH: list[str] = [
    # Legal / regulatory
    'lawsuit', 'sued', 'charges', 'indicted', 'fraud', 'investigation',
    'probe', 'sec charges', 'antitrust', 'class action', 'penalty', 'fine',
    'sanction', 'violated', 'compliance failure',
    # Operational
    'recall', 'product defect', 'safety issue', 'outage', 'breach',
    'hack', 'cyberattack', 'data leak', 'supply disruption',
    # Financial distress
    'bankruptcy', 'insolvency', 'default', 'debt concern', 'liquidity crunch',
    'write-off', 'writedown', 'impairment', 'goodwill impairment',
    'restructuring charge',
    # Earnings / guidance
    'miss', 'missed', 'misses', 'disappoints', 'disappointing',
    'below expectations', 'revenue decline', 'profit warning',
    'guidance cut', 'guidance lowered', 'outlook cut', 'margin pressure',
    'revenue shortfall', 'earnings miss',
    # Analyst / market
    'downgrade', 'sell rating', 'underperform', 'price target cut',
    'layoffs', 'job cuts', 'headcount reduction',
    # Macro risk
    'tariff', 'trade war', 'recession fears', 'rate hike pressure',
    'inflation surge',
]

BULLISH: list[str] = [
    # Earnings / guidance
    'beat', 'beats', 'surpasses', 'above expectations', 'earnings beat',
    'revenue beat', 'guidance raised', 'guidance increase', 'raised outlook',
    'record revenue', 'record profit', 'record earnings', 'strong demand',
    'margin expansion',
    # Analyst / market
    'upgrade', 'buy rating', 'outperform', 'overweight', 'price target raised',
    'price target increase', 'initiates buy', 'strong buy',
    # Corporate actions (bullish signal)
    'buyback', 'share repurchase', 'dividend increase', 'special dividend',
    'acquisition', 'strategic deal', 'contract win', 'partnership',
    'new product launch', 'market share gain', 'expansion',
    # Macro tailwind
    'rate cut', 'stimulus', 'deregulation', 'tariff relief',
    'strong consumer', 'robust demand', 'positive outlook',
]

# Pre-compile for speed
_BEARISH_RE = re.compile('|'.join(re.escape(t) for t in BEARISH), re.IGNORECASE)
_BULLISH_RE = re.compile('|'.join(re.escape(t) for t in BULLISH), re.IGNORECASE)


def _score_text(text: str) -> float:
    """Score a text snippet in [-1.0, 1.0]. 0.0 if no signal."""
    bearish = len(_BEARISH_RE.findall(text))
    bullish = len(_BULLISH_RE.findall(text))
    total = bearish + bullish
    if total == 0:
        return 0.0
    return (bullish - bearish) / total


def _extract_tickers(text: str, scan_set: set[str] | None = None) -> set[str]:
    """Return every watched ticker mentioned in text (ticker or alias)."""
    target = scan_set if scan_set is not None else WATCHLIST
    found: set[str] = set()
    for ticker, aliases in TICKER_ALIASES.items():
        if ticker not in target:
            continue
        # Bare ticker: word-boundary, case-sensitive (avoid 'ms' in 'customers')
        if re.search(r'\b' + re.escape(ticker) + r'\b', text):
            found.add(ticker)
            continue
        # Company name aliases: case-insensitive
        text_lower = text.lower()
        if any(alias in text_lower for alias in aliases):
            found.add(ticker)
    return found


def _active_tickers() -> set[str]:
    """
    Build a targeted scan set: current positions + active pair candidates.
    Falls back to the full WATCHLIST if neither file exists or is readable.
    This keeps news scoring focused on assets that matter right now.
    """
    tickers: set[str] = set()

    # Tickers we actually hold
    try:
        pf = os.path.join(TRADING_ROOT, 'portfolio_state.json')
        if os.path.exists(pf):
            with open(pf) as f:
                positions = json.load(f)
            tickers.update(sym for sym, qty in positions.items() if qty != 0)
    except Exception:
        pass

    # Tickers in the active pair list (what we might trade next cycle)
    try:
        pairs_file = os.path.join(TRADING_ROOT, 'discovered_pairs.json')
        if not os.path.exists(pairs_file):
            pairs_file = None
        if pairs_file:
            with open(pairs_file) as f:
                d = json.load(f)
            for pair in d.get('pairs', []):
                tickers.update(pair)
    except Exception:
        pass

    return tickers if tickers else WATCHLIST


def main() -> None:
    if not os.path.exists(NEWS_JSONL):
        print(f"[sentiment] JSONL not found: {NEWS_JSONL}")
        print("[sentiment] Start OpenAlice and wait one collection cycle (~10 min).")
        sys.exit(0)

    scan_set   = _active_tickers()
    now_utc    = datetime.now(timezone.utc)
    cutoff_ms  = (now_utc - timedelta(hours=LOOKBACK_HOURS)).timestamp() * 1000

    # ticker → [score, score, ...] across all matching articles
    raw: dict[str, list[float]] = {t: [] for t in scan_set}
    total_articles = 0
    matched = 0

    with open(NEWS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue

            if rec.get('pubTs', 0) < cutoff_ms:
                continue

            total_articles += 1
            combined = rec.get('title', '') + ' ' + rec.get('content', '')
            tickers  = _extract_tickers(combined, scan_set)
            if not tickers:
                continue

            matched += 1
            score = _score_text(combined)
            for t in tickers:
                raw[t].append(score)

    # Average per ticker; omit tickers with zero articles (strategy defaults to 0.0)
    scores: dict[str, float] = {}
    for ticker, vals in raw.items():
        if vals:
            scores[ticker] = round(sum(vals) / len(vals), 4)

    payload = {
        'generated_at':  now_utc.isoformat(),
        'lookback_hours': LOOKBACK_HOURS,
        'article_count':  total_articles,
        'scores': scores,
    }

    with open(SENTIMENT_FILE, 'w') as fh:
        json.dump(payload, fh, indent=2)

    active = {k: v for k, v in scores.items() if v != 0.0}
    vetoes = {k: v for k, v in active.items() if abs(v) >= 0.3}
    print(f"[sentiment] watching {len(scan_set)} tickers | {total_articles} articles | {matched} matched")
    print(f"[sentiment] scored: {active}")
    if vetoes:
        print(f"[sentiment] VETO triggers (|score|≥0.3): {vetoes}")


if __name__ == '__main__':
    main()
