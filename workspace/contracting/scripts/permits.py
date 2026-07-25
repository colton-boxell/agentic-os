#!/usr/bin/env python3
"""permits.py — deterministic parse of Edmonton open-data building permits
into contracting's signal schema.

Unlike signals.py (which structures fuzzy scraped/searched web text via
Hermes), the City of Edmonton's open-data portal returns clean structured
JSON (Socrata) — no LLM needed, no rate-limit dependency, never stale
(permits are issued daily). This is the direct fix for paywalled/stale lead
sources: a free, public, first-party dataset instead of a scraped forum post.
"""
import argparse
import hashlib
import json
import re
import sys
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from signals import write_signals  # noqa: E402

HEADER_RE = re.compile(r"^===\s*\S+\s*===\n", re.MULTILINE)
FENCE_RE = re.compile(r"```(?:json)?\n?|```")


def build_query_url(cfg: dict, now: datetime) -> str:
    """Build the Socrata SoQL query URL from config.yaml's permit_source block."""
    since = (now - timedelta(days=cfg["lookback_days"])).strftime("%Y-%m-%d")
    keyword_clauses = " OR ".join(
        f"upper(job_description) like '%{kw.upper()}%'" for kw in cfg["keywords"]
    )
    where = f"issue_date > '{since}' AND ({keyword_clauses})"
    params = {
        "$select": "row_id,issue_date,job_category,job_description,address,neighbourhood",
        "$where": where,
        "$order": "issue_date DESC",
        "$limit": str(cfg["limit"]),
    }
    return cfg["dataset_url"] + "?" + urllib.parse.urlencode(params)


def _strip_wrapper(text: str) -> str:
    """Strip Ren's '=== <url> ===' block header and any markdown code fence."""
    text = HEADER_RE.sub("", text, count=1)
    text = FENCE_RE.sub("", text)
    return text.strip()


def _parse_records(text: str) -> list[dict]:
    text = _strip_wrapper(text)
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        pass
    # Ren's scrape lane truncates at CHARS_PER_SOURCE — recover whole records
    # only (fields are flat/scalar by construction, so no nested braces).
    out = []
    for m in re.finditer(r"\{[^{}]*\}", text):
        try:
            out.append(json.loads(m.group(0)))
        except json.JSONDecodeError:
            continue
    return out


def _urgency(issue_date: str, now: datetime) -> str:
    try:
        d = datetime.fromisoformat(issue_date.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    if d.tzinfo is None:
        d = d.replace(tzinfo=now.tzinfo)
    age = now - d
    if age <= timedelta(days=7):
        return "this_week"
    if age <= timedelta(days=30):
        return "this_month"
    return "flexible"


def _sid(record: dict) -> str:
    key = f"{record.get('address', '')}|{record.get('issue_date', '')}|{record.get('job_description', '')}"
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def permits_to_signals(text: str, niche: str, source_url: str, now: datetime) -> list[dict]:
    # Colton needs a link he can personally verify each lead against — the
    # batch query URL returns up to `limit` unrelated permits, not the one
    # named in the lead. row_id scopes the API to that exact record.
    base_url = source_url.split("?", 1)[0]
    out = []
    for r in _parse_records(text):
        desc = (r.get("job_description") or "").strip()
        address = (r.get("address") or "").strip()
        if not desc or not address:
            continue
        category = r.get("job_category") or "Building Permit"
        summary = f"Permit filed ({category}): {desc} — {address}"
        row_id = (r.get("row_id") or "").strip()
        record_source = f"{base_url}?row_id={row_id}" if row_id else source_url
        out.append({
            "id": _sid(r),
            "niche": niche,
            "source": record_source,
            "job_summary": summary,
            "location_area": r.get("neighbourhood") or "unknown",
            "urgency": _urgency(r.get("issue_date", ""), now),
            "discovered_at": now.isoformat(),
        })
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--niche", required=True)
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    now = datetime.now().astimezone()
    sigs = permits_to_signals(sys.stdin.read(), args.niche, args.source_url, now)
    p = write_signals(sigs, Path(args.out), now)
    print(f"{len(sigs)} permit signals -> {p}")
