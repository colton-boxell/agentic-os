#!/usr/bin/env python3
"""qualify.py — score signals, promote to job leads, expire stale inventory.

Dedupe key is the signal id (sha1 of source+summary). Scraped leads expire on a
48h clock by default: stale leads delivered to a client are a refund conversation.
"""
import argparse
import glob
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

URGENCY_POINTS = {"asap": 40, "this_week": 35, "this_month": 25, "flexible": 15, "unknown": 0}

NICHE_SYNONYMS = {
    "ev_chargers": ["ev", "charger", "tesla", "wall connector", "level 2", "nema 14-50", "evse", "charging station"]
}


def _term_in(term: str, text: str) -> bool:
    # Word-boundary match — a bare substring check lets short/generic terms
    # like "ev" false-positive inside unrelated words ("device", "elevator").
    return re.search(r"\b" + re.escape(term) + r"\b", text) is not None


def score_signal(signal: dict, niche_label: str) -> int:
    score = 20  # has required fields at all
    terms = [t.lower() for t in niche_label.split() if len(t) > 2]
    synonyms = NICHE_SYNONYMS.get(signal.get("niche", ""), [])
    all_terms = terms + synonyms
    summary = signal["job_summary"].lower()
    score += 25 * min(2, sum(1 for t in all_terms if _term_in(t, summary))) // 2 + \
             (25 if any(_term_in(t, summary) for t in all_terms) else 0)
    score += URGENCY_POINTS.get(signal.get("urgency", "unknown"), 0)
    if signal.get("location_area") and signal["location_area"].lower() != "unknown":
        score += 15
    return min(score, 100)


def qualify(signals: list[dict], existing_leads: list[dict], cfg: dict, now: datetime) -> list[dict]:
    seen = {l["id"] for l in existing_leads}
    out = []
    for s in signals:
        if s["id"] in seen:
            continue
        sc = score_signal(s, cfg["niche_label"])
        if sc < cfg["qualify_threshold"]:
            continue
        out.append({**s, "status": "qualified", "score": sc, "contact": {},
                    "delivered_to": None, "notified": False,
                    "expiry": (now + timedelta(hours=cfg["expiry_hours"])).isoformat()})
    return out


def expire_leads(leads: list[dict], now: datetime) -> int:
    n = 0
    for l in leads:
        if l.get("status") in ("raw", "qualified", "packaged") and \
                datetime.fromisoformat(l["expiry"]) < now:
            l["status"] = "expired"
            n += 1
    return n


def _load_dir(pattern: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(pattern)):
        out.extend(json.loads(Path(f).read_text()))
    return out


if __name__ == "__main__":
    import yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--signals-dir", required=True)
    ap.add_argument("--leads-dir", required=True)
    args = ap.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    now = datetime.now().astimezone()

    signals = _load_dir(f"{args.signals_dir}/signals_*.json")
    leads_dir = Path(args.leads_dir)
    leads_dir.mkdir(parents=True, exist_ok=True)
    today_file = leads_dir / f"leads_{now:%Y-%m-%d}.json"
    existing = _load_dir(f"{args.leads_dir}/leads_*.json")

    new = qualify(signals, existing, cfg, now)
    today = json.loads(today_file.read_text()) if today_file.exists() else []
    today.extend(new)
    expired = expire_leads(today, now)
    today_file.write_text(json.dumps(today, indent=2))
    print(f"qualified={len(new)} expired={expired}")
