#!/usr/bin/env python3
"""signals.py — normalize Hermes-structured demand signals into validated records.

PII rule: scraped signals never carry personal contact info. Phone numbers and
emails are stripped from summaries; contact enrichment happens only via the
intake form (spec: 2026-07-16-contracting-lead-engine-design.md).
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

PHONE_RE = re.compile(r"(\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}")
EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
# A real listing link: http(s) scheme + a host with a dot. Rejects the
# placeholders Hermes emits when the research had no link ("null", "N/A", "#",
# bare hostnames) so those never become leads with null/garbage source links.
URL_RE = re.compile(r"^https?://[^\s/]+\.[^\s]+", re.IGNORECASE)
REQUIRED = ("summary", "url", "area")


def _valid_url(u) -> bool:
    return isinstance(u, str) and bool(URL_RE.match(u.strip()))


def _sid(url: str) -> str:
    # URL alone, not summary: Hermes rewords the same post's summary on every
    # re-scrape, so hashing summary text minted a fresh id for the same
    # underlying post each day and let it re-qualify as a "new" lead forever.
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def normalize_signals(raw_text: str, niche: str, now: datetime) -> list[dict]:
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for rec in data:
        if not isinstance(rec, dict) or not all(rec.get(k) for k in REQUIRED):
            continue
        if not _valid_url(rec["url"]):          # placeholder/non-URL -> never a lead
            continue
        summary = EMAIL_RE.sub("", PHONE_RE.sub("", rec["summary"])).strip()
        out.append({
            "id": _sid(rec["url"]),
            "niche": niche,
            "source": rec["url"],
            "job_summary": summary,
            "location_area": rec["area"],
            "urgency": rec.get("urgency", "unknown"),
            "discovered_at": now.isoformat(),
        })
    return out


def write_signals(signals: list[dict], out_dir: Path, now: datetime) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"signals_{now:%Y-%m-%d}.json"
    existing = {s["id"]: s for s in json.loads(path.read_text())} if path.exists() else {}
    for s in signals:
        existing.setdefault(s["id"], s)
    path.write_text(json.dumps(list(existing.values()), indent=2))
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    now = datetime.now().astimezone()
    sigs = normalize_signals(sys.stdin.read(), args.niche, now)
    p = write_signals(sigs, Path(args.out), now)
    print(f"{len(sigs)} signals -> {p}")
