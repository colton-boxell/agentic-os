"""
Arbitrage discrepancy detection between Polymarket and Kalshi.

Cross-venue market matching, spread calculation, and opportunity sizing via
fractional Kelly criterion.
"""

from typing import Optional
from .models import MarketSnapshot, ArbOpportunity


import json
import logging
import os
import re
from datetime import date
from pathlib import Path
from rapidfuzz import fuzz
from typing import List, Tuple

from .models import MarketSnapshot, ArbOpportunity

_log = logging.getLogger(__name__)
_OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
_MATCH_LOG = f"{_OS_ROOT}/workspace/trading/data/match_scores.jsonl"
_NEGATION = {" not ", " won t ", " wont ", " lose ", " fail "}


def normalize_question(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace.

    This creates a simple canonical form for fuzzy matching.
    """
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def match_markets(
    poly: List[MarketSnapshot],
    kalshi: List[MarketSnapshot],
    min_similarity: float = 0.85,
    config: Optional[dict] = None,
) -> List[Tuple[MarketSnapshot, MarketSnapshot]]:
    """Fuzzy‑match markets by normalized question text.

    Returns a list of paired snapshots where the similarity score meets or exceeds
    ``min_similarity`` (0‑1 range). Uses rapidfuzz's token sort ratio.
    """
    if config is not None:
        min_similarity = config.get("matching", {}).get("min_similarity", min_similarity)
    matches: List[Tuple[MarketSnapshot, MarketSnapshot]] = []
    kalshi_index = {normalize_question(m.question): m for m in kalshi}
    today = str(date.today())
    for p in poly:
        norm = normalize_question(p.question)
        candidates = []
        log_entries = []
        for k_norm, k_snap in kalshi_index.items():
            score = fuzz.token_sort_ratio(norm, k_norm) / 100.0
            if score > 0.5:
                log_entries.append({"date": today, "poly_q": norm, "kalshi_q": k_norm, "score": round(score, 4)})
            candidates.append((score, k_norm, k_snap))
        if log_entries:
            try:
                Path(_MATCH_LOG).parent.mkdir(parents=True, exist_ok=True)
                with open(_MATCH_LOG, "a") as _f:
                    for entry in log_entries:
                        _f.write(json.dumps(entry) + "\n")
            except OSError:
                pass
        candidates.sort(key=lambda x: (-x[0], x[1]))
        if not candidates or candidates[0][0] < min_similarity:
            continue
        best_score, best_norm, best_match = candidates[0]
        poly_neg = any(w in " " + norm + " " for w in _NEGATION)
        kalshi_neg = any(w in " " + best_norm + " " for w in _NEGATION)
        if poly_neg != kalshi_neg:
            _log.warning("Negation mismatch, skipping: poly=%r kalshi=%r score=%.3f", norm, best_norm, best_score)
            continue
        matches.append((p, best_match))
    return matches


def compute_spread(
    poly: MarketSnapshot,
    kalshi: MarketSnapshot,
) -> Tuple[float, float]:
    """Compute two directional spreads in basis points.

    Returns ``(poly_buy_kalshi_sell, kalshi_buy_poly_sell)``.
    """
    # Polymarket ask for YES vs Kalshi bid for YES (buy poly, sell kalshi)
    poly_buy = (poly.yes_ask - kalshi.yes_bid) * 10_000
    # Kalshi ask for YES vs Polymarket bid for YES (buy kalshi, sell poly)
    kalshi_buy = (kalshi.yes_ask - poly.yes_bid) * 10_000
    return poly_buy, kalshi_buy


def kelly_size(
    edge: float,
    odds: float,
    bankroll: float,
    fractional: float = 0.25,
) -> float:
    """Fractional Kelly position sizing.

    ``edge`` and ``odds`` are expressed as decimals (e.g., 0.05 for 5%).
    """
    if odds <= 0:
        return 0.0
    kelly = edge / odds
    return max(0.0, min(bankroll, fractional * kelly * bankroll))


def detect_opportunities(
    pairs: List[Tuple[MarketSnapshot, MarketSnapshot]],
    config: dict,
    bankroll: float,
) -> List[ArbOpportunity]:
    """Filter matched pairs, compute spreads, and size via Kelly.

    Returns a list of ``ArbOpportunity`` sorted by expected edge (descending).
    """
    min_spread = config["thresholds"]["min_spread_bps"]
    max_size_pct = config["risk"]["max_single_market_usd"] / config["risk"]["max_gross_exposure_usd"]
    opps: List[ArbOpportunity] = []
    for poly, kalshi in pairs:
        spread_poly, spread_kalshi = compute_spread(poly, kalshi)
        # Choose the direction with the larger positive spread
        if spread_poly <= 0 and spread_kalshi <= 0:
            continue
        if spread_poly >= spread_kalshi:
            spread = spread_poly
            buy_venue, sell_venue = "polymarket", "kalshi"
            buy_snap, sell_snap = poly, kalshi
        else:
            spread = spread_kalshi
            buy_venue, sell_venue = "kalshi", "polymarket"
            buy_snap, sell_snap = kalshi, poly
        if spread < min_spread:
            continue
        # Edge as decimal (bps -> 0.0001)
        edge = spread / 10_000.0
        # Approximate odds from buy side ask price
        odds = 1.0 - buy_snap.yes_ask if buy_venue == "polymarket" else 1.0 - buy_snap.yes_ask
        size = kelly_size(edge, odds, bankroll, config["risk"]["fractional_kelly"])
        # Cap by per‑market limit
        size = min(size, config["risk"]["max_single_market_usd"])
        opp = ArbOpportunity(
            market_pair=(buy_snap, sell_snap),
            spread_bps=spread,
            max_size=size,
            expected_edge=edge * size,
            confidence=spread / 1_000.0,  # crude confidence proxy
        )
        opps.append(opp)
    opps.sort(key=lambda o: o.expected_edge, reverse=True)
    return opps

